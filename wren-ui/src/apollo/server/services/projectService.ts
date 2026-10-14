import crypto from 'crypto';
import * as fs from 'fs';
import path from 'path';
import { getLogger } from '@server/utils';
import {
  IProjectRepository,
  WREN_AI_CONNECTION_INFO,
  IDataSourceRepository,
} from '../repositories';
import { Project } from '../repositories';
import {
  CompactTable,
  IDataSourceMetadataService,
  RecommendConstraint,
} from './metadataService';
import { DataSourceName } from '../types';
import {
  RecommendationQuestion,
  RecommendationQuestionStatus,
  WrenAIError,
  WrenAILanguage,
} from '@server/models/adaptor';
import { encryptConnectionInfo } from '../dataSource';
import { IWrenAIAdaptor } from '../adaptors';
import { RecommendQuestionResultStatus } from './askingService';
import { IMDLService } from './mdlService';
import { ProjectRecommendQuestionBackgroundTracker } from '../backgrounds';
import { ITelemetry } from '../telemetry/telemetry';
import { getConfig } from '../config';

const config = getConfig();

const logger = getLogger('ProjectService');
logger.level = 'debug';

const SENSITIVE_PROPERTY_NAME = new Set([
  'credentials',
  'password',
  'awsSecretKey',
  'privateKey',
]);
export interface ProjectData {
  displayName: string;
  type: DataSourceName;
  connectionInfo: WREN_AI_CONNECTION_INFO;
}

export interface ProjectRecommendationQuestionsResult {
  status: RecommendQuestionResultStatus;
  questions: RecommendationQuestion[];
  error: WrenAIError;
}
export interface IProjectService {
  createProject: (projectData: ProjectData) => Promise<Project>;
  updateProject: (
    projectId: number,
    projectData: Partial<Project>,
  ) => Promise<Project>;
  getGeneralConnectionInfo: (project: Project) => Record<string, any>;
  getProjectDataSourceTables: (
    project?: Project,
    projectId?: number,
  ) => Promise<CompactTable[]>;
  getProjectDataSourceVersion: (
    project?: Project,
    projectId?: number,
  ) => Promise<string>;
  getProjectSuggestedConstraint: (
    project?: Project,
    projectId?: number,
  ) => Promise<RecommendConstraint[]>;

  getCurrentProject: (explicitModelSetId?: number | null) => Promise<Project>;
  getProjectById: (projectId: number) => Promise<Project>;
  writeCredentialFile: (
    credentials: JSON,
    persistCredentialDir: string,
  ) => string;
  deleteProject: (projectId: number) => Promise<void>;
  getProjectRecommendationQuestions: (
    explicitModelSetId?: number | null,
  ) => Promise<ProjectRecommendationQuestionsResult>;

  // recommend questions
  generateProjectRecommendationQuestions: (
    explicitModelSetId?: number | null,
  ) => Promise<void>;
  // KDAPT: append additional generated questions (preserving existing ones).
  appendProjectRecommendationQuestions: (
    explicitModelSetId?: number | null,
  ) => Promise<void>;
}

export class ProjectService implements IProjectService {
  private projectRepository: IProjectRepository;
  private metadataService: IDataSourceMetadataService;
  private mdlService: IMDLService;
  private wrenAIAdaptor: IWrenAIAdaptor;
  private projectRecommendQuestionBackgroundTracker: ProjectRecommendQuestionBackgroundTracker;
  // KDAPT multi-model: optional. When wired, createProject also creates a
  // shared data_source row so subsequent ModelSets can reuse the connection.
  private dataSourceRepository?: IDataSourceRepository;
  constructor({
    projectRepository,
    metadataService,
    mdlService,
    wrenAIAdaptor,
    telemetry,
    dataSourceRepository,
  }: {
    projectRepository: IProjectRepository;
    metadataService: IDataSourceMetadataService;
    mdlService: IMDLService;
    wrenAIAdaptor: IWrenAIAdaptor;
    telemetry: ITelemetry;
    dataSourceRepository?: IDataSourceRepository;
  }) {
    this.projectRepository = projectRepository;
    this.metadataService = metadataService;
    this.mdlService = mdlService;
    this.wrenAIAdaptor = wrenAIAdaptor;
    this.dataSourceRepository = dataSourceRepository;
    this.projectRecommendQuestionBackgroundTracker =
      new ProjectRecommendQuestionBackgroundTracker({
        projectRepository,
        telemetry,
        wrenAIAdaptor,
      });
  }
  public async updateProject(
    projectId: number,
    projectData: Partial<Project>,
  ): Promise<Project> {
    return await this.projectRepository.updateOne(projectId, projectData);
  }

  public async getProjectDataSourceVersion(
    project?: Project,
    projectId?: number,
  ): Promise<string> {
    const usedProject = project
      ? project
      : projectId
        ? await this.getProjectById(projectId)
        : await this.getCurrentProject();
    return await this.metadataService.getVersion(usedProject);
  }

  public async generateProjectRecommendationQuestions(
    explicitModelSetId?: number | null,
  ): Promise<void> {
    // KDAPT multi-model: scope to the active ModelSet so the regenerated
    // questions are persisted on the correct project row.
    const project = await this.getCurrentProject(explicitModelSetId);
    if (!project) {
      throw new Error(`Project not found`);
    }
    const { manifest } = await this.mdlService.makeCurrentModelMDL(project.id);
    const recommendQuestionResult =
      await this.wrenAIAdaptor.generateRecommendationQuestions({
        manifest,
        // KDAPT multi-model: scope recommendation generation/embeddings to
        // this ModelSet so the AI service partitions Qdrant correctly.
        projectId: String(project.id),
        ...this.getProjectRecommendationQuestionsConfig(project),
      });

    const updatedProject = await this.projectRepository.updateOne(project.id, {
      queryId: recommendQuestionResult.queryId,
      questionsStatus: RecommendationQuestionStatus.GENERATING,
      questions: [],
      questionsError: null,
    });

    if (
      !this.projectRecommendQuestionBackgroundTracker.isExist(updatedProject)
    ) {
      this.projectRecommendQuestionBackgroundTracker.addTask(updatedProject);
    } else {
      logger.debug(
        `Generate Project Recommendation Questions Task ${updatedProject.id} already exists, skip adding`,
      );
    }
  }

  // KDAPT: append more recommended questions to a project's existing batch.
  // Passes the existing question texts as `previousQuestions` so the AI
  // service produces questions that DON'T repeat what's already there.
  // The background tracker merges the new ones in (dedup by question text)
  // instead of replacing.
  public async appendProjectRecommendationQuestions(
    explicitModelSetId?: number | null,
  ): Promise<void> {
    // Always re-fetch fresh from the DB by id so we don't rely on stale
    // cached project state (and so we can guarantee we got the project
    // the caller actually asked for).
    let project: Project;
    if (explicitModelSetId) {
      project = await this.projectRepository.findOneBy({
        id: explicitModelSetId,
      } as any);
    } else {
      project = await this.getCurrentProject(explicitModelSetId);
    }
    if (!project) {
      throw new Error(
        `Project not found (explicitModelSetId=${explicitModelSetId})`,
      );
    }
    logger.info(
      `[KDAPT] appendProjectRecommendationQuestions: explicitId=${explicitModelSetId} resolvedProject.id=${project.id} displayName=${project.displayName} existingQuestionCount=${(project.questions || []).length}`,
    );

    const { manifest } = await this.mdlService.makeCurrentModelMDL(project.id);
    const baseline = (project.questions || []) as any[];
    const previousQuestions = baseline.map((q) => q.question).filter(Boolean);

    const recommendQuestionResult =
      await this.wrenAIAdaptor.generateRecommendationQuestions({
        manifest,
        projectId: String(project.id),
        previousQuestions,
        // Pull base config and OVERRIDE regenerate to false. The AI
        // service's `regenerate=true` triggers an internal second pass
        // to fill empty categories — undesirable for "Add more" because
        // the second pass spawns more LLM calls each tracker poll
        // observes mid-flight, looking like a loop in logs.
        ...this.getProjectRecommendationQuestionsConfig(project),
        regenerate: false,
      });

    // Set queryId + status=GENERATING but PRESERVE existing questions so
    // the UI keeps showing them while the new batch is being generated.
    const updatedProject = await this.projectRepository.updateOne(project.id, {
      queryId: recommendQuestionResult.queryId,
      questionsStatus: RecommendationQuestionStatus.GENERATING,
      // questions: KEEP — do not wipe
      questionsError: null,
    });

    if (
      !this.projectRecommendQuestionBackgroundTracker.isExist(updatedProject)
    ) {
      this.projectRecommendQuestionBackgroundTracker.addTaskAppendMode(
        updatedProject,
        baseline,
      );
      logger.info(
        `[KDAPT] tracker addTaskAppendMode: project.id=${project.id} queryId=${recommendQuestionResult.queryId} baselineCount=${baseline.length}`,
      );
    } else {
      logger.warn(
        `[KDAPT] Append Project Recommendation Questions Task ${updatedProject.id} already exists, skip adding (a previous generation is still in flight — wait for it to finish)`,
      );
    }
  }

  public async getProjectRecommendationQuestions(
    explicitModelSetId?: number | null,
  ) {
    // KDAPT multi-model: prefer the caller-supplied id (from
    // ctx.requestScope.modelSetId) over relying on AsyncLocalStorage.
    // Without this, switching ModelSets in the UI doesn't change which
    // project's `questions` row is read — the home page keeps showing
    // the first project's recommended questions.
    const project = await this.projectRepository.getCurrentProject(
      explicitModelSetId,
    );
    if (!project) {
      throw new Error(`Project not found`);
    }
    const result: ProjectRecommendationQuestionsResult = {
      status: RecommendQuestionResultStatus.NOT_STARTED,
      questions: [],
      error: null,
    };
    if (project.queryId) {
      result.status = project.questionsStatus
        ? RecommendQuestionResultStatus[project.questionsStatus]
        : result.status;
      result.questions = project.questions || [];
      result.error = project.questionsError as WrenAIError;
    }
    return result;
  }

  public async getCurrentProject(explicitModelSetId?: number | null) {
    return await this.projectRepository.getCurrentProject(explicitModelSetId);
  }

  public async getProjectById(projectId: number) {
    return await this.projectRepository.findOneBy({ id: projectId });
  }

  public async getProjectDataSourceTables(
    project?: Project,
    projectId?: number,
  ) {
    const usedProject = project
      ? project
      : projectId
        ? await this.getProjectById(projectId)
        : await this.getCurrentProject();
    return await this.metadataService.listTables(usedProject);
  }

  public async getProjectSuggestedConstraint(
    project?: Project,
    projectId?: number,
  ) {
    const usedProject = project
      ? project
      : projectId
        ? await this.getProjectById(projectId)
        : await this.getCurrentProject();
    return await this.metadataService.listConstraints(usedProject);
  }

  public async createProject(projectData: ProjectData) {
    const encryptedConnectionInfo = encryptConnectionInfo(
      projectData.type,
      projectData.connectionInfo,
    );

    // KDAPT multi-model: persist a data_source row for sharing across
    // ModelSets. Reuse an existing data_source of the same type when one
    // already exists — the design assumption is "one shared datasource per
    // deployment", and re-running the legacy onboarding would otherwise
    // accumulate orphan rows in the dropdown.
    let dataSourceId: number | undefined;
    if (this.dataSourceRepository) {
      const existing = await this.dataSourceRepository.findAllBy({
        type: projectData.type as any,
      });
      let dataSource;
      if (existing.length > 0) {
        // Refresh credentials + display name on the existing row so a
        // re-onboarding still updates the shared connection info.
        const reused = existing[0];
        dataSource = await this.dataSourceRepository.updateOne(reused.id, {
          displayName: projectData.displayName,
          connectionInfo: encryptedConnectionInfo as any,
        } as any);
        logger.debug(
          `Reusing existing DataSource id=${reused.id} (type=${projectData.type})`,
        );
      } else {
        dataSource = await this.dataSourceRepository.createOne({
          displayName: projectData.displayName,
          type: projectData.type,
          connectionInfo: encryptedConnectionInfo as any,
        });
        logger.debug(`DataSource created (id=${dataSource.id}).`);
      }
      dataSourceId = dataSource.id;
    }

    const projectValue: any = {
      displayName: projectData.displayName,
      type: projectData.type,
      catalog: 'wrenai',
      schema: 'public',
      connectionInfo: encryptedConnectionInfo,
    };
    if (dataSourceId !== undefined) projectValue.dataSourceId = dataSourceId;

    logger.debug('Creating project...');
    const project = await this.projectRepository.createOne(projectValue);
    return project;
  }

  public writeCredentialFile(credentials: JSON, persistCredentialDir: string) {
    // create persist_credential_dir if not exists
    if (!fs.existsSync(persistCredentialDir)) {
      fs.mkdirSync(persistCredentialDir, { recursive: true });
    }
    // file name will be the hash of the credentials, file path is current working directory
    // convert credentials from base64 to string and replace all the matched "\n" with "\\n",  there are many \n in the "private_key" property
    const credentialString = JSON.stringify(credentials);
    const fileName = crypto
      .createHash('md5')
      .update(credentialString)
      .digest('hex');

    const filePath = path.join(persistCredentialDir, `${fileName}.json`);
    // check if file exists
    if (fs.existsSync(filePath)) {
      logger.debug(`File ${filePath} already exists`);
      return filePath;
    }
    fs.writeFileSync(filePath, credentialString);
    logger.debug(`Wrote credentials to file`);
    return filePath;
  }

  public async deleteProject(projectId: number): Promise<void> {
    await this.projectRepository.deleteOne(projectId);
  }

  public getGeneralConnectionInfo(project) {
    return Object.entries(project.connectionInfo).reduce(
      (acc, [key, value]) => {
        if (!SENSITIVE_PROPERTY_NAME.has(key)) {
          acc[key] = value;
        }
        return acc;
      },
      {},
    );
  }

  private getProjectRecommendationQuestionsConfig(project: Project) {
    return {
      maxCategories: config.projectRecommendationQuestionMaxCategories,
      maxQuestions: config.projectRecommendationQuestionsMaxQuestions,
      regenerate: true,
      configuration: {
        language: WrenAILanguage[project.language] || WrenAILanguage.EN,
      },
    };
  }
}
