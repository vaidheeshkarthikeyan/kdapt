import { IKdaptAuthAdaptor } from '@server/adaptors/kdaptAuthAdaptor';
import { IUserRepository, User } from '@server/repositories/userRepository';
import { IRoleRepository } from '@server/repositories/roleRepository';
import {
  IUserProjectRoleRepository,
  UserProjectRoleWithRoleName,
} from '@server/repositories/userProjectRoleRepository';

export interface UserWithRoles extends User {
  roles: { projectId: number; roleName: string }[];
}

export interface IUserService {
  listUsers(): Promise<UserWithRoles[]>;
  inviteUser(
    adminToken: string,
    input: {
      email: string;
      password: string;
      fullName?: string;
      isAdmin?: boolean;
    },
  ): Promise<User>;
  assignRole(
    userId: number,
    projectId: number,
    roleName: string,
  ): Promise<UserProjectRoleWithRoleName>;
  removeRole(userId: number, projectId: number): Promise<number>;
  listProjectRoles(projectId: number): Promise<UserProjectRoleWithRoleName[]>;
  deleteUser(adminToken: string, userId: number): Promise<void>;
  setLastActiveProject(userId: number, projectId: number): Promise<User>;
}

export class UserService implements IUserService {
  constructor(
    private kdaptAuth: IKdaptAuthAdaptor,
    private userRepository: IUserRepository,
    private roleRepository: IRoleRepository,
    private userProjectRoleRepository: IUserProjectRoleRepository,
  ) {}

  public async listUsers(): Promise<UserWithRoles[]> {
    const users = await this.userRepository.findAll({ order: 'created_at' });
    return Promise.all(
      users.map(async (u) => {
        const assignments = await this.userProjectRoleRepository.findAllForUser(
          u.id,
        );
        return {
          ...u,
          roles: assignments.map((a) => ({
            projectId: a.projectId,
            roleName: a.roleName,
          })),
        };
      }),
    );
  }

  public async inviteUser(
    adminToken: string,
    input: {
      email: string;
      password: string;
      fullName?: string;
      isAdmin?: boolean;
    },
  ): Promise<User> {
    const remote = await this.kdaptAuth.createUser(adminToken, input);
    return this.userRepository.upsertFromAuth({
      externalId: remote.id,
      email: remote.email,
      fullName: remote.full_name,
      isAdmin: remote.is_admin,
    });
  }

  public async assignRole(
    userId: number,
    projectId: number,
    roleName: string,
  ): Promise<UserProjectRoleWithRoleName> {
    const role = await this.roleRepository.findByName(roleName);
    if (!role) throw new Error(`Unknown role: ${roleName}`);
    await this.userProjectRoleRepository.upsertAssignment(
      userId,
      projectId,
      role.id,
    );
    const updated = await this.userProjectRoleRepository.findForUserAndProject(
      userId,
      projectId,
    );
    if (!updated) throw new Error('Assignment lookup failed after upsert');
    return updated;
  }

  public async removeRole(userId: number, projectId: number): Promise<number> {
    return this.userProjectRoleRepository.removeAssignment(userId, projectId);
  }

  public async listProjectRoles(
    projectId: number,
  ): Promise<UserProjectRoleWithRoleName[]> {
    return this.userProjectRoleRepository.findAllForProject(projectId);
  }

  public async deleteUser(adminToken: string, userId: number): Promise<void> {
    const local = await this.userRepository.findOneBy({ id: userId });
    if (!local) return;
    await this.kdaptAuth.deleteUser(adminToken, local.externalId);
    await this.userRepository.deleteOne(userId);
  }

  public async setLastActiveProject(
    userId: number,
    projectId: number,
  ): Promise<User> {
    return this.userRepository.updateOne(userId, {
      lastActiveProjectId: projectId,
    });
  }
}
