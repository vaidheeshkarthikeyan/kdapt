import axios from 'axios';
import { Readable } from 'stream';
import {
  AskCandidateType,
  AskDetailInput,
  AskDetailResult,
  AskHistory,
  AskResult,
  AskResultStatus,
  AsyncQueryResponse,
  RecommendationQuestionsInput,
  RecommendationQuestionsResult,
  WrenAIDeployStatusEnum,
  WrenAISystemStatus,
  WrenAIDeployResponse,
  DeployData,
  AskInput,
  TextBasedAnswerInput,
  TextBasedAnswerResult,
  ChartInput,
  ChartAdjustmentInput,
  ChartResult,
  ChartStatus,
  PivotSuggestionInput,
  PivotSuggestionAsync,
  PivotSuggestionResult,
  PivotSuggestionStatus,
  TextBasedAnswerStatus,
  SqlPairResult,
  SqlPairStatus,
  QuestionInput,
  QuestionsResult,
  QuestionsStatus,
  GenerateInstructionInput,
  InstructionStatus,
  InstructionResult,
  AskFeedbackInput,
  AskFeedbackResult,
  AskFeedbackStatus,
  ForecastInput,
  ForecastResult,
  ForecastStatus,
  FullReportInput,
  FullReportResult,
  FullReportStatus,
  DrillDownAdjustmentInput,
  DrillDownAdjustmentResult,
} from '@server/models/adaptor';
import { getLogger } from '@server/utils';
import * as Errors from '@server/utils/error';
import { SqlPair } from '../repositories';
import { ThreadResponse } from '@server/repositories';

const logger = getLogger('WrenAIAdaptor');
logger.level = 'debug';

const getAIServiceError = (error: any) => {
  const { data } = error.response || {};
  return data?.detail
    ? `${error.message}, detail: ${data.detail}`
    : error.message;
};

export interface IWrenAIAdaptor {
  deploy(deployData: DeployData): Promise<WrenAIDeployResponse>;
  delete(projectId: number): Promise<void>;

  /**
   * Ask AI service a question.
   * AI service will return anwser candidates containing sql.
   * 1. use ask() to ask a question, AI service will return a queryId
   * 2. use getAskResult() to get the result of the queryId
   * 3. use cancelAsk() to cancel the query
   **/
  ask(input: AskInput): Promise<AsyncQueryResponse>;
  cancelAsk(queryId: string): Promise<void>;
  getAskResult(queryId: string): Promise<AskResult>;
  getAskStreamingResult(queryId: string): Promise<Readable>;

  /**
   * After you choose a candidate, you can request AI service to generate the detail.
   * 1. use generateAskDetail() to generate the detail. AI service will return a queryId
   * 2. use getAskDetailResult() to get the result of the queryId
   */
  generateAskDetail(input: AskDetailInput): Promise<AsyncQueryResponse>;
  getAskDetailResult(queryId: string): Promise<AskDetailResult>;

  /**
   * Generate recommendation questions
   */
  generateRecommendationQuestions(
    input: RecommendationQuestionsInput,
  ): Promise<AsyncQueryResponse>;
  getRecommendationQuestionsResult(
    queryId: string,
  ): Promise<RecommendationQuestionsResult>;

  /**
   * Get text-based answer from SQL
   */
  createTextBasedAnswer(
    input: TextBasedAnswerInput,
  ): Promise<AsyncQueryResponse>;
  getTextBasedAnswerResult(queryId: string): Promise<TextBasedAnswerResult>;
  streamTextBasedAnswer(queryId: string): Promise<Readable>;

  /**
   * Chart related APIs
   */
  generateChart(input: ChartInput): Promise<AsyncQueryResponse>;
  getChartResult(queryId: string): Promise<ChartResult>;
  cancelChart(queryId: string): Promise<void>;
  adjustChart(input: ChartAdjustmentInput): Promise<AsyncQueryResponse>;
  getChartAdjustmentResult(queryId: string): Promise<ChartResult>;
  cancelChartAdjustment(queryId: string): Promise<void>;
  generateNewChart(input: ChartInput): Promise<AsyncQueryResponse>;
  getNewChartResult(queryId: string): Promise<ChartResult>;
  cancelNewChart(queryId: string): Promise<void>;
  adjustNewChart(input: ChartAdjustmentInput): Promise<AsyncQueryResponse>;
  getNewChartAdjustmentResult(queryId: string): Promise<ChartResult>;
  cancelNewChartAdjustment(queryId: string): Promise<void>;

  /** Pivot suggestion APIs */
  generatePivotSuggestion(
    input: PivotSuggestionInput,
  ): Promise<PivotSuggestionAsync>;
  getPivotSuggestionResult(queryId: string): Promise<PivotSuggestionResult>;
  cancelPivotSuggestion(queryId: string): Promise<void>;

  /**
   * Sql Pair APIs
   */
  deploySqlPair(
    projectId: number,
    sqlPair: { question: string; sql: string },
  ): Promise<AsyncQueryResponse>;
  getSqlPairResult(queryId: string): Promise<SqlPairResult>;
  deleteSqlPairs(projectId: number, sqlPairIds: number[]): Promise<void>;
  generateQuestions(input: QuestionInput): Promise<AsyncQueryResponse>;
  getQuestionsResult(queryId: string): Promise<Partial<QuestionsResult>>;

  /**
   * instruction related APIs
   */
  generateInstruction(
    input: GenerateInstructionInput[],
  ): Promise<AsyncQueryResponse>;
  getInstructionResult(queryId: string): Promise<InstructionResult>;
  deleteInstructions(ids: number[], projectId: number): Promise<void>;

  /**
   * Ask feedback APIs
   */
  createAskFeedback(input: AskFeedbackInput): Promise<AsyncQueryResponse>;
  getAskFeedbackResult(queryId: string): Promise<AskFeedbackResult>;
  cancelAskFeedback(queryId: string): Promise<void>;

  /**
   * Forecast APIs (darts-prediction)
   */
  generateForecast(input: ForecastInput): Promise<AsyncQueryResponse>;
  getForecastResult(queryId: string): Promise<ForecastResult>;
  cancelForecast(queryId: string): Promise<void>;

  /**
   * Full Report APIs — pandas-aggregated structured answer over ALL rows.
   */
  generateFullReport(input: FullReportInput): Promise<AsyncQueryResponse>;
  getFullReportResult(queryId: string): Promise<FullReportResult>;
  cancelFullReport(queryId: string): Promise<void>;

  /**
   * Drill Down adjustment APIs — refines an existing pivot config via a
   * free-form hint. Initial drill-down AI call reuses generatePivotSuggestion.
   */
  adjustDrillDown(
    input: DrillDownAdjustmentInput,
  ): Promise<AsyncQueryResponse>;
  getDrillDownAdjustmentResult(
    queryId: string,
  ): Promise<DrillDownAdjustmentResult>;
  cancelDrillDownAdjustment(queryId: string): Promise<void>;

  /**
   * Calls the AI service to generate a single SQL value-expression for a
   * calculated field, given a plain-English description and the columns of
   * the source model. Synchronous: returns the expression directly.
   */
  generateCalculatedFieldExpression(input: {
    description: string;
    columns: Array<{ name: string; type: string; description?: string }>;
    modelName: string;
    dataSource: string;
  }): Promise<{ expression: string; reason?: string }>;
}

export class WrenAIAdaptor implements IWrenAIAdaptor {
  private readonly wrenAIBaseEndpoint: string;

  constructor({ wrenAIBaseEndpoint }: { wrenAIBaseEndpoint: string }) {
    this.wrenAIBaseEndpoint = wrenAIBaseEndpoint;
  }

  public async delete(projectId: number): Promise<void> {
    try {
      if (!projectId) {
        throw new Error('Project ID is required');
      }
      const url = `${this.wrenAIBaseEndpoint}/v1/semantics`;
      const response = await axios.delete(url, {
        params: {
          project_id: projectId.toString(),
        },
      });

      if (response.status === 200) {
        logger.info(`Wren AI: Deleted semantics for project ${projectId}`);
      } else {
        throw new Error(`Failed to delete semantics. ${response.data?.error}`);
      }
    } catch (error: any) {
      throw new Error(
        `Wren AI: Failed to delete semantics: ${getAIServiceError(error)}`,
      );
    }
  }

  public async deploySqlPair(
    projectId: number,
    sqlPair: Partial<SqlPair>,
  ): Promise<AsyncQueryResponse> {
    try {
      const body = {
        sql_pairs: [
          {
            id: `${sqlPair.id}`,
            sql: sqlPair.sql,
            question: sqlPair.question,
          },
        ],
        project_id: projectId.toString(),
      };

      return axios
        .post(`${this.wrenAIBaseEndpoint}/v1/sql-pairs`, body)
        .then((res) => {
          return { queryId: res.data.event_id };
        });
    } catch (err: any) {
      logger.debug(
        `Got error when deploying SQL pair: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }
  public async getSqlPairResult(queryId: string): Promise<SqlPairResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/sql-pairs/${queryId}`,
      );
      const { status, error } = this.transformStatusAndError(res.data);
      return {
        status: status as SqlPairStatus,
        error,
      };
    } catch (err: any) {
      logger.debug(
        `Got error when getting SQL pair result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }
  public async deleteSqlPairs(
    projectId: number,
    sqlPairIds: number[],
  ): Promise<void> {
    try {
      await axios.delete(`${this.wrenAIBaseEndpoint}/v1/sql-pairs`, {
        data: {
          sql_pair_ids: sqlPairIds.map((id) => id.toString()),
          project_id: projectId.toString(),
        },
      });
      return;
    } catch (err: any) {
      logger.debug(
        `Got error when deleting SQL pair: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  /**
   * Ask AI service a question.
   * AI service will return anwser candidates containing sql.
   */

  public async ask(input: AskInput): Promise<AsyncQueryResponse> {
    try {
      const res = await axios.post(`${this.wrenAIBaseEndpoint}/v1/asks`, {
        query: input.query,
        id: input.deployId,
        // KDAPT multi-model: snake_case field — Pydantic on the AI service
        // expects `project_id` exactly. Without this, the retrieval pipelines
        // run unfiltered and pull schema chunks from EVERY ModelSet, causing
        // cross-model SQL hallucinations (e.g. asking views, getting SQL
        // that references trialbalance tables).
        project_id: String(input.projectId),
        histories: this.transformHistoryInput(input.histories),
        configurations: input.configurations,
      });
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(`Got error when asking wren AI: ${getAIServiceError(err)}`);
      throw err;
    }
  }

  public async cancelAsk(queryId: string): Promise<void> {
    // make PATCH request /v1/asks/:query_id to cancel the query
    try {
      await axios.patch(`${this.wrenAIBaseEndpoint}/v1/asks/${queryId}`, {
        status: 'stopped',
      });
    } catch (err: any) {
      logger.debug(`Got error when canceling ask: ${getAIServiceError(err)}`);
      throw err;
    }
  }

  public async getAskResult(queryId: string): Promise<AskResult> {
    // make GET request /v1/asks/:query_id/result to get the result
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/asks/${queryId}/result`,
      );
      return this.transformAskResult(res.data);
    } catch (err: any) {
      logger.debug(
        `Got error when getting ask result: ${getAIServiceError(err)}`,
      );
      // throw err;
      throw Errors.create(Errors.GeneralErrorCodes.INTERNAL_SERVER_ERROR, {
        originalError: err,
      });
    }
  }

  public async getAskStreamingResult(queryId: string): Promise<Readable> {
    // make GET request /v1/asks/:query_id/streaming-result to get the streaming result
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/asks/${queryId}/streaming-result`,
        { responseType: 'stream' },
      );
      return res.data;
    } catch (err: any) {
      logger.debug(
        `Got error when getting ask streaming result: ${getAIServiceError(err)}`,
      );
      // throw err;
      throw Errors.create(Errors.GeneralErrorCodes.INTERNAL_SERVER_ERROR, {
        originalError: err,
      });
    }
  }

  /**
   * After you choose a candidate, you can request AI service to generate the detail.
   */

  public async generateAskDetail(
    input: AskDetailInput,
  ): Promise<AsyncQueryResponse> {
    try {
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/ask-details`,
        {
          query: input.query,
          sql: input.sql,
          // KDAPT multi-model: snake_case for AI-service Pydantic.
          project_id: String(input.projectId),
          configurations: input.configurations,
        },
      );
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(
        `Got error when generating ask detail: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getAskDetailResult(queryId: string): Promise<AskDetailResult> {
    // make GET request /v1/ask-details/:query_id/result to get the result
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/ask-details/${queryId}/result`,
      );
      return this.transformAskDetailResult(res.data);
    } catch (err: any) {
      logger.debug(
        `Got error when getting ask detail result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async deploy(deployData: DeployData): Promise<WrenAIDeployResponse> {
    const { manifest, hash, projectId } = deployData;
    try {
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/semantics-preparations`,
        {
          mdl: JSON.stringify(manifest),
          id: hash,
          // KDAPT multi-model: tag the indexing with the ModelSet so
          // retrievals can filter to the right project_id partition.
          project_id: String(projectId),
        },
      );
      const deployId = res.data.id;
      logger.debug(
        `Wren AI: Deploying wren AI, hash: ${hash}, deployId: ${deployId}`,
      );
      const deploySuccess = await this.waitDeployFinished(deployId);
      if (deploySuccess) {
        logger.debug(`Wren AI: Deploy wren AI success, hash: ${hash}`);
        return { status: WrenAIDeployStatusEnum.SUCCESS };
      } else {
        return {
          status: WrenAIDeployStatusEnum.FAILED,
          error: `Wren AI: Deploy wren AI failed or timeout, hash: ${hash}`,
        };
      }
    } catch (err: any) {
      logger.debug(
        `Got error when deploying to wren AI, hash: ${hash}. Error: ${err.message}`,
      );
      return {
        status: WrenAIDeployStatusEnum.FAILED,
        error: `Wren AI Error: deployment hash:${hash}, ${err.message}`,
      };
    }
  }

  public async generateRecommendationQuestions(
    input: RecommendationQuestionsInput,
  ): Promise<AsyncQueryResponse> {
    const body = {
      mdl: JSON.stringify(input.manifest),
      previous_questions: input.previousQuestions,
      max_questions: input.maxQuestions,
      max_categories: input.maxCategories,
      configuration: input.configuration,
      // KDAPT multi-model: scope the recommendation generation to one
      // ModelSet so the AI service indexes/retrieves embeddings under the
      // right project_id partition.
      project_id: input.projectId ? String(input.projectId) : undefined,
    };
    logger.info(`Wren AI: Generating recommendation questions`);
    try {
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/question-recommendations`,
        body,
      );
      logger.info(
        `Wren AI: Generating recommendation questions, queryId: ${res.data.id}`,
      );
      return { queryId: res.data.id };
    } catch (err: any) {
      logger.debug(
        `Got error when generating recommendation questions: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getRecommendationQuestionsResult(
    queryId: string,
  ): Promise<RecommendationQuestionsResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/question-recommendations/${queryId}`,
      );
      return this.transformRecommendationQuestionsResult(res.data);
    } catch (err: any) {
      logger.debug(
        `Got error when getting recommendation questions result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async createTextBasedAnswer(
    input: TextBasedAnswerInput,
  ): Promise<AsyncQueryResponse> {
    const body = {
      query: input.query,
      sql: input.sql,
      sql_data: input.sqlData,
      thread_id: input.threadId,
      user_id: input.userId,
      // KDAPT multi-model: snake_case for AI-service Pydantic.
      project_id: String(input.projectId),
      configurations: input.configurations,
    };
    // make POST request /v1/sql-answers to create text-based answer
    try {
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/sql-answers`,
        body,
      );
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(
        `Got error when creating text-based answer: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getTextBasedAnswerResult(
    queryId: string,
  ): Promise<TextBasedAnswerResult> {
    // make GET request /v1/sql-answers/:query_id to get the result
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/sql-answers/${queryId}`,
      );
      return this.transformTextBasedAnswerResult(res.data);
    } catch (err: any) {
      logger.debug(
        `Got error when getting text-based answer result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async streamTextBasedAnswer(queryId: string): Promise<Readable> {
    // make GET request /v1/sql-answers/:query_id/streaming to get the streaming result
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/sql-answers/${queryId}/streaming`,
        { responseType: 'stream' },
      );
      return res.data;
    } catch (err: any) {
      logger.debug(
        `Got error when getting text-based answer streaming result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async generateChart(input: ChartInput): Promise<AsyncQueryResponse> {
    try {
      const res = await axios.post(`${this.wrenAIBaseEndpoint}/v1/charts`, {
        query: input.query,
        sql: input.sql,
        // KDAPT multi-model: was being sent as `projectId` (camelCase) when
        // the whole input was forwarded; Pydantic on the AI service ignored
        // it. Now sent in snake_case so the chart generator scopes to the
        // right ModelSet.
        project_id: input.projectId ? String(input.projectId) : undefined,
        configurations: input.configurations,
      });
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(`Got error when creating chart: ${getAIServiceError(err)}`);
      throw err;
    }
  }

  public async getChartResult(queryId: string): Promise<ChartResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/charts/${queryId}`,
      );
      return this.transformChartResult(res.data);
    } catch (err: any) {
      logger.debug(
        `Got error when getting chart result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async cancelChart(queryId: string): Promise<void> {
    try {
      await axios.patch(`${this.wrenAIBaseEndpoint}/v1/charts/${queryId}`, {
        status: 'stopped',
      });
    } catch (err: any) {
      logger.debug(`Got error when canceling chart: ${getAIServiceError(err)}`);
      throw err;
    }
  }

  public async adjustChart(
    input: ChartAdjustmentInput,
  ): Promise<AsyncQueryResponse> {
    try {
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/chart-adjustments`,
        this.transformChartAdjustmentInput(input),
      );
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(`Got error when adjusting chart: ${getAIServiceError(err)}`);
      throw err;
    }
  }

  public async getChartAdjustmentResult(queryId: string): Promise<ChartResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/chart-adjustments/${queryId}`,
      );
      return this.transformChartResult(res.data);
    } catch (err: any) {
      logger.debug(
        `Got error when getting chart adjustment result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async cancelChartAdjustment(queryId: string): Promise<void> {
    try {
      await axios.patch(
        `${this.wrenAIBaseEndpoint}/v1/chart-adjustments/${queryId}`,
        {
          status: 'stopped',
        },
      );
    } catch (err: any) {
      logger.debug(
        `Got error when canceling chart adjustment: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async generateNewChart(
    input: ChartInput,
  ): Promise<AsyncQueryResponse> {
    try {
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/new-charts`,
        {
          query: input.query,
          sql: input.sql,
          // Same camelCase→snake_case fix as generateChart.
          project_id: input.projectId ? String(input.projectId) : undefined,
          configurations: input.configurations,
        },
      );
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(
        `Got error when creating new chart: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getNewChartResult(queryId: string): Promise<ChartResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/new-charts/${queryId}`,
      );
      return this.transformChartResult(res.data);
    } catch (err: any) {
      logger.debug(
        `Got error when getting new chart result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async cancelNewChart(queryId: string): Promise<void> {
    try {
      await axios.patch(`${this.wrenAIBaseEndpoint}/v1/new-charts/${queryId}`, {
        status: 'stopped',
      });
    } catch (err: any) {
      logger.debug(
        `Got error when canceling new chart: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async adjustNewChart(
    input: ChartAdjustmentInput,
  ): Promise<AsyncQueryResponse> {
    try {
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/new-chart-adjustments`,
        this.transformChartAdjustmentInput(input),
      );
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(
        `Got error when adjusting new chart: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getNewChartAdjustmentResult(
    queryId: string,
  ): Promise<ChartResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/new-chart-adjustments/${queryId}`,
      );
      return this.transformChartResult(res.data);
    } catch (err: any) {
      logger.debug(
        `Got error when getting new chart adjustment result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async cancelNewChartAdjustment(queryId: string): Promise<void> {
    try {
      await axios.patch(
        `${this.wrenAIBaseEndpoint}/v1/new-chart-adjustments/${queryId}`,
        {
          status: 'stopped',
        },
      );
    } catch (err: any) {
      logger.debug(
        `Got error when canceling new chart adjustment: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  // ── Pivot suggestion ───────────────────────────────────────────────────
  public async generatePivotSuggestion(
    input: PivotSuggestionInput,
  ): Promise<PivotSuggestionAsync> {
    try {
      const body = {
        query: input.query,
        sql: input.sql,
        project_id: input.projectId,
        configurations: input.configurations,
      };
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/pivot-suggestions`,
        body,
      );
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(
        `Got error when generating pivot suggestion: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getPivotSuggestionResult(
    queryId: string,
  ): Promise<PivotSuggestionResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/pivot-suggestions/${queryId}`,
      );
      const body = res.data;
      const status = (body?.status ?? 'failed') as PivotSuggestionStatus;
      const out: PivotSuggestionResult = { status };
      if (body?.error) {
        out.error = {
          code: body.error?.code,
          message: body.error?.message,
        };
      }
      const r = body?.response;
      if (r) {
        out.response = {
          reasoning: r.reasoning ?? '',
          description: r.description ?? '',
          rows: Array.isArray(r.rows) ? r.rows : [],
          cols: Array.isArray(r.cols) ? r.cols : [],
          values: Array.isArray(r.values)
            ? r.values.map((v: any) => ({
                field: v.field,
                aggregation: v.aggregation,
              }))
            : [],
          totals: {
            rowGrandTotals: !!r.totals?.row_grand_totals,
            rowSubTotals: !!r.totals?.row_sub_totals,
            colGrandTotals: !!r.totals?.col_grand_totals,
            colSubTotals: !!r.totals?.col_sub_totals,
          },
        };
      }
      return out;
    } catch (err: any) {
      logger.debug(
        `Got error when getting pivot suggestion result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async cancelPivotSuggestion(queryId: string): Promise<void> {
    try {
      await axios.patch(
        `${this.wrenAIBaseEndpoint}/v1/pivot-suggestions/${queryId}`,
        { status: 'stopped' },
      );
    } catch (err: any) {
      logger.debug(
        `Got error when canceling pivot suggestion: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async generateQuestions(
    input: QuestionInput,
  ): Promise<AsyncQueryResponse> {
    try {
      const body = {
        sqls: input.sqls,
        project_id: input.projectId.toString(),
        configurations: input.configurations,
      };

      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/sql-questions`,
        body,
      );
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(
        `Got error when generating questions: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async generateInstruction(
    input: GenerateInstructionInput[],
  ): Promise<AsyncQueryResponse> {
    const body = {
      instructions: input.map((item) => ({
        id: item.id.toString(),
        instruction: item.instruction,
        questions: item.questions,
        is_default: item.isDefault,
      })),
      project_id: input[0]?.projectId.toString(),
    };
    try {
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/instructions`,
        body,
      );
      return { queryId: res.data.event_id };
    } catch (err: any) {
      logger.debug(
        `Got error when generating instruction: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getQuestionsResult(
    queryId: string,
  ): Promise<Partial<QuestionsResult>> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/sql-questions/${queryId}`,
      );
      const { status, error } = this.transformStatusAndError(res.data);
      return {
        status: status as QuestionsStatus,
        error,
        questions: res.data.questions || [],
      };
    } catch (err: any) {
      logger.debug(
        `Got error when getting questions result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getInstructionResult(
    queryId: string,
  ): Promise<InstructionResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/instructions/${queryId}`,
      );
      return this.transformStatusAndError(res.data) as InstructionResult;
    } catch (err: any) {
      logger.debug(
        `Got error when getting instruction result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async deleteInstructions(
    ids: number[],
    projectId: number,
  ): Promise<void> {
    try {
      await axios.delete(`${this.wrenAIBaseEndpoint}/v1/instructions`, {
        data: {
          instruction_ids: ids.map((id) => id.toString()),
          project_id: projectId.toString(),
        },
      });
    } catch (err: any) {
      logger.debug(
        `Got error when deleting instruction: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async createAskFeedback(
    input: AskFeedbackInput,
  ): Promise<AsyncQueryResponse> {
    try {
      const body = {
        question: input.question,
        tables: input.tables,
        sql_generation_reasoning: input.sqlGenerationReasoning,
        sql: input.sql,
        project_id: input.projectId.toString(),
        configurations: input.configurations,
      };
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/ask-feedbacks`,
        body,
      );
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(
        `Got error when creating ask feedback: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getAskFeedbackResult(
    queryId: string,
  ): Promise<AskFeedbackResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/ask-feedbacks/${queryId}`,
      );
      return this.transformAskFeedbackResult(res.data);
    } catch (err: any) {
      logger.debug(
        `Got error when getting ask feedback result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async cancelAskFeedback(queryId: string): Promise<void> {
    try {
      await axios.patch(
        `${this.wrenAIBaseEndpoint}/v1/ask-feedbacks/${queryId}`,
        {
          status: 'stopped',
        },
      );
    } catch (err: any) {
      logger.debug(
        `Got error when canceling ask feedback: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async generateForecast(
    input: ForecastInput,
  ): Promise<AsyncQueryResponse> {
    try {
      const res = await axios.post(`${this.wrenAIBaseEndpoint}/v1/forecasts`, {
        sql: input.sql,
        date_column: input.dateColumn,
        target_column: input.targetColumn,
        periods: input.periods ?? 12,
        frequency: input.frequency ?? 'MS',
        models: input.models ?? ['exponential_smoothing', 'arima', 'prophet'],
        train_split: input.trainSplit ?? 0.85,
        num_samples: input.numSamples ?? 200,
        title: input.title ?? 'Forecast',
        project_id: input.projectId,
      });
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(
        `Got error when creating forecast: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getForecastResult(queryId: string): Promise<ForecastResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/forecasts/${queryId}`,
      );
      const body = res.data;
      const status = body.status?.toUpperCase() as ForecastStatus;
      const error = body.error
        ? {
            code: Errors.GeneralErrorCodes.AI_SERVICE_UNDEFINED_ERROR,
            message: body.error?.message || body.error,
          }
        : undefined;
      const response =
        status === ForecastStatus.FINISHED
          ? {
              plotlyHtml: body.response?.plotly_html ?? '',
              results: body.response?.results ?? {},
              executionTimeMs: body.response?.execution_time_ms,
            }
          : undefined;
      return { status, response, error };
    } catch (err: any) {
      logger.debug(
        `Got error when getting forecast result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async cancelForecast(queryId: string): Promise<void> {
    try {
      await axios.patch(`${this.wrenAIBaseEndpoint}/v1/forecasts/${queryId}`, {
        status: 'stopped',
      });
    } catch (err: any) {
      logger.debug(
        `Got error when canceling forecast: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async generateFullReport(
    input: FullReportInput,
  ): Promise<AsyncQueryResponse> {
    try {
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/full-reports`,
        {
          query: input.query,
          sql: input.sql,
          rows: input.rows,
          columns: input.columns,
          custom_instruction: input.customInstruction,
          project_id: input.projectId,
          configurations: input.configurations,
        },
      );
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(
        `Got error when creating full report: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getFullReportResult(queryId: string): Promise<FullReportResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/full-reports/${queryId}`,
      );
      const body = res.data;
      const status = body.status?.toUpperCase() as FullReportStatus;
      const error = body.error
        ? {
            code: Errors.GeneralErrorCodes.AI_SERVICE_UNDEFINED_ERROR,
            message: body.error?.message || body.error,
          }
        : undefined;
      const response =
        status === FullReportStatus.FINISHED && body.response
          ? {
              rowCount: body.response.row_count ?? 0,
              aggregatesSummary: body.response.aggregates_summary ?? {},
              structuredAnswer: body.response.structured_answer ?? {
                executive_summary: '',
                kpis: [],
                key_findings: [],
                narrative: '',
                recommendations: [],
              },
              suggestedGroupings: body.response.suggested_groupings ?? {
                primary: null,
                secondary: null,
                subtotal_columns: [],
              },
            }
          : undefined;
      return { status, response, error };
    } catch (err: any) {
      logger.debug(
        `Got error when getting full report result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async cancelFullReport(queryId: string): Promise<void> {
    try {
      await axios.patch(
        `${this.wrenAIBaseEndpoint}/v1/full-reports/${queryId}`,
        { status: 'stopped' },
      );
    } catch (err: any) {
      logger.debug(
        `Got error when canceling full report: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  // ── Drill Down adjustment ───────────────────────────────────────────────
  public async adjustDrillDown(
    input: DrillDownAdjustmentInput,
  ): Promise<AsyncQueryResponse> {
    try {
      const res = await axios.post(
        `${this.wrenAIBaseEndpoint}/v1/drill-down-adjustments`,
        {
          query: input.query,
          sql: input.sql,
          prior_pivot_config: input.priorPivotConfig,
          hint: input.hint,
          data: input.data,
          project_id: input.projectId,
          configurations: input.configurations,
        },
      );
      return { queryId: res.data.query_id };
    } catch (err: any) {
      logger.debug(
        `Got error when adjusting drill down: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async getDrillDownAdjustmentResult(
    queryId: string,
  ): Promise<DrillDownAdjustmentResult> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/drill-down-adjustments/${queryId}`,
      );
      const body = res.data;
      const status = (body?.status ?? 'failed') as PivotSuggestionStatus;
      const out: DrillDownAdjustmentResult = { status };
      if (body?.error) {
        out.error = {
          code: body.error?.code,
          message: body.error?.message,
        };
      }
      const r = body?.response;
      if (r) {
        out.response = {
          reasoning: r.reasoning ?? '',
          description: r.description ?? '',
          rows: Array.isArray(r.rows) ? r.rows : [],
          cols: Array.isArray(r.cols) ? r.cols : [],
          values: Array.isArray(r.values)
            ? r.values.map((v: any) => ({
                field: v.field,
                aggregation: v.aggregation,
              }))
            : [],
          totals: {
            rowGrandTotals: !!r.totals?.row_grand_totals,
            rowSubTotals: !!r.totals?.row_sub_totals,
            colGrandTotals: !!r.totals?.col_grand_totals,
            colSubTotals: !!r.totals?.col_sub_totals,
          },
        };
      }
      return out;
    } catch (err: any) {
      logger.debug(
        `Got error when getting drill down adjustment result: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  public async cancelDrillDownAdjustment(queryId: string): Promise<void> {
    try {
      await axios.patch(
        `${this.wrenAIBaseEndpoint}/v1/drill-down-adjustments/${queryId}`,
        { status: 'stopped' },
      );
    } catch (err: any) {
      logger.debug(
        `Got error when canceling drill down adjustment: ${getAIServiceError(err)}`,
      );
      throw err;
    }
  }

  private transformAskFeedbackResult(body: any): AskFeedbackResult {
    const { status, error } = this.transformStatusAndError(body);
    return {
      status: status as AskFeedbackStatus,
      error,
      response:
        body.response?.map((result: any) => ({
          sql: result.sql,
          type: result.type?.toUpperCase() as AskCandidateType,
        })) || [],
      traceId: body.trace_id,
      invalidSql: body.invalid_sql,
    };
  }

  private transformChartAdjustmentInput(input: ChartAdjustmentInput) {
    const { query, sql, adjustmentOption, chartSchema, configurations } = input;
    return {
      query,
      sql,
      adjustment_option: {
        chart_type: adjustmentOption.chartType
          ? adjustmentOption.chartType.toLowerCase()
          : null,
        x_axis: adjustmentOption.xAxis,
        y_axis: adjustmentOption.yAxis,
        x_offset: adjustmentOption.xOffset,
        color: adjustmentOption.color,
        theta: adjustmentOption.theta,
        // Free-form refinement used by the new AntD-Plots adjustment
        // pipeline. Ignored by the legacy Vega-Lite path.
        hint: adjustmentOption.hint,
      },
      chart_schema: chartSchema,
      // KDAPT multi-model: snake_case for AI-service Pydantic.
      project_id: input.projectId ? String(input.projectId) : undefined,
      configurations,
    };
  }

  private transformChartResult(body: any): ChartResult {
    const { status, error } = this.transformStatusAndError(body);
    return {
      status: status as ChartStatus,
      error,
      response: {
        reasoning: body.response?.reasoning,
        chartType: body.response?.chart_type,
        chartSchema: body.response?.chart_schema,
      },
    };
  }

  private transformTextBasedAnswerResult(body: any): TextBasedAnswerResult {
    const { status, error } = this.transformStatusAndError(body);
    return {
      status: status as TextBasedAnswerStatus,
      numRowsUsedInLLM: body.num_rows_used_in_llm,
      error,
    };
  }

  private async waitDeployFinished(deployId: string): Promise<boolean> {
    let deploySuccess = false;
    // timeout after 30 seconds
    for (let waitTime = 1; waitTime <= 7; waitTime++) {
      try {
        const status = await this.getDeployStatus(deployId);
        logger.debug(`Wren AI: Deploy status: ${status}`);
        if (status === WrenAISystemStatus.FINISHED) {
          deploySuccess = true;
          break;
        } else if (status === WrenAISystemStatus.FAILED) {
          break;
        } else if (status === WrenAISystemStatus.INDEXING) {
          // do nothing
        } else {
          logger.debug(`Wren AI: Unknown Wren AI deploy status: ${status}`);
          return;
        }
      } catch (err: any) {
        throw err;
      }
      await new Promise((resolve) => setTimeout(resolve, waitTime * 1000));
    }
    return deploySuccess;
  }

  private async getDeployStatus(deployId: string): Promise<WrenAISystemStatus> {
    try {
      const res = await axios.get(
        `${this.wrenAIBaseEndpoint}/v1/semantics-preparations/${deployId}/status`,
      );
      if (res.data.error) {
        // passing AI response error string to catch block
        throw new Error(res.data.error);
      }
      return res.data?.status.toUpperCase() as WrenAISystemStatus;
    } catch (err: any) {
      logger.debug(
        `Got error in API /v1/semantics-preparations/${deployId}/status: ${err.message}`,
      );
      throw err;
    }
  }

  private transformAskResult(body: any): AskResult {
    const { status, error } = this.transformStatusAndError(body);
    const candidates = (body?.response || []).map((candidate: any) => ({
      type: candidate?.type?.toUpperCase() as AskCandidateType,
      sql: candidate.sql,
      viewId: candidate?.viewId ? Number(candidate.viewId) : null,
      sqlpairId: candidate?.sqlpairId ? Number(candidate.sqlpairId) : null,
    }));

    return {
      type: body?.type,
      status: status as AskResultStatus,
      error,
      response: candidates,
      rephrasedQuestion: body?.rephrased_question,
      intentReasoning: body?.intent_reasoning,
      sqlGenerationReasoning: body?.sql_generation_reasoning,
      retrievedTables: body?.retrieved_tables,
      invalidSql: body?.invalid_sql,
      traceId: body?.trace_id,
    };
  }

  private transformRecommendationQuestionsResult(
    body: any,
  ): RecommendationQuestionsResult {
    const { status, error } = this.transformStatusAndError(body);
    return {
      ...body,
      status,
      error,
    };
  }

  private transformAskDetailResult(body: any): AskDetailResult {
    const { type } = body;
    const { status, error } = this.transformStatusAndError(body);

    // snake_case to camelCase
    const steps = (body?.response?.steps || []).map((step: any) => ({
      summary: step.summary,
      sql: step.sql,
      cteName: step.cte_name,
    }));

    return {
      type,
      status: status as AskResultStatus,
      error,
      response: {
        description: body?.response?.description,
        steps,
      },
    };
  }

  private transformStatusAndError(body: any): {
    status:
      | AskResultStatus
      | TextBasedAnswerStatus
      | ChartStatus
      | SqlPairStatus
      | QuestionsStatus
      | InstructionStatus
      | AskFeedbackStatus;
    error?: {
      code: Errors.GeneralErrorCodes;
      message: string;
      shortMessage: string;
    } | null;
  } {
    // transform status to enum
    const status = body?.status?.toUpperCase();

    if (!status) {
      throw new Error(`Unknown ask status: ${body?.status}`);
    }

    // use custom error to transform error
    const code = body?.error?.code;
    const isShowAIServiceErrorMessage =
      code === Errors.GeneralErrorCodes.NO_RELEVANT_SQL ||
      code === Errors.GeneralErrorCodes.AI_SERVICE_UNDEFINED_ERROR;

    const error = code
      ? Errors.create(
          code,
          isShowAIServiceErrorMessage
            ? {
                customMessage: body?.error?.message,
              }
            : undefined,
        )
      : null;

    // format custom error into WrenAIError that is used in graphql
    const formattedError = error
      ? {
          code: error.extensions.code as Errors.GeneralErrorCodes,
          message: error.message,
          shortMessage: error.extensions.shortMessage as string,
        }
      : null;

    return {
      status,
      error: formattedError,
    };
  }

  private transformHistoryInput(histories: ThreadResponse[]): AskHistory[] {
    if (!histories) {
      return [];
    }

    // make it snake_case
    return histories.map((history) => ({
      sql: history.sql,
      question: history.question,
    }));
  }

  public async generateCalculatedFieldExpression(input: {
    description: string;
    columns: Array<{ name: string; type: string; description?: string }>;
    modelName: string;
    dataSource: string;
  }): Promise<{ expression: string; reason?: string }> {
    try {
      const url = `${this.wrenAIBaseEndpoint}/v1/sql-expressions`;
      const body = {
        description: input.description,
        columns: input.columns,
        model_name: input.modelName,
        data_source: input.dataSource,
      };
      const res = await axios.post(url, body, { timeout: 60_000 });
      if (res.data?.status !== 'succeeded') {
        const msg = res.data?.error?.message || 'Generation failed';
        throw new Error(msg);
      }
      return {
        expression: res.data?.expression || '',
        reason: res.data?.reason,
      };
    } catch (error: any) {
      throw new Error(
        `Wren AI: Failed to generate calc-field expression: ${getAIServiceError(error)}`,
      );
    }
  }
}
