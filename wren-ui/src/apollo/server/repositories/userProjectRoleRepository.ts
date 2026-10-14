import { Knex } from 'knex';
import { BaseRepository, IBasicRepository } from './baseRepository';

export interface UserProjectRole {
  id: number;
  userId: number;
  projectId: number;
  roleId: number;
  createdAt?: string;
  updatedAt?: string;
}

export interface UserProjectRoleWithRoleName extends UserProjectRole {
  roleName: string;
}

export interface IUserProjectRoleRepository
  extends IBasicRepository<UserProjectRole> {
  findForUserAndProject(
    userId: number,
    projectId: number,
  ): Promise<UserProjectRoleWithRoleName | null>;
  findAllForUser(userId: number): Promise<UserProjectRoleWithRoleName[]>;
  findAllForProject(projectId: number): Promise<UserProjectRoleWithRoleName[]>;
  upsertAssignment(
    userId: number,
    projectId: number,
    roleId: number,
  ): Promise<UserProjectRole>;
  removeAssignment(userId: number, projectId: number): Promise<number>;
}

export class UserProjectRoleRepository
  extends BaseRepository<UserProjectRole>
  implements IUserProjectRoleRepository
{
  constructor(knexPg: Knex) {
    super({ knexPg, tableName: 'user_project_role' });
  }

  public async findForUserAndProject(
    userId: number,
    projectId: number,
  ): Promise<UserProjectRoleWithRoleName | null> {
    const row = await this.knex(this.tableName)
      .join('role', 'user_project_role.role_id', 'role.id')
      .where({
        'user_project_role.user_id': userId,
        'user_project_role.project_id': projectId,
      })
      .select(
        'user_project_role.*',
        'role.name as role_name',
      )
      .first();
    if (!row) return null;
    return this.transformWithRoleName(row);
  }

  public async findAllForUser(
    userId: number,
  ): Promise<UserProjectRoleWithRoleName[]> {
    const rows = await this.knex(this.tableName)
      .join('role', 'user_project_role.role_id', 'role.id')
      .where('user_project_role.user_id', userId)
      .select('user_project_role.*', 'role.name as role_name');
    return rows.map((r) => this.transformWithRoleName(r));
  }

  public async findAllForProject(
    projectId: number,
  ): Promise<UserProjectRoleWithRoleName[]> {
    const rows = await this.knex(this.tableName)
      .join('role', 'user_project_role.role_id', 'role.id')
      .where('user_project_role.project_id', projectId)
      .select('user_project_role.*', 'role.name as role_name');
    return rows.map((r) => this.transformWithRoleName(r));
  }

  public async upsertAssignment(
    userId: number,
    projectId: number,
    roleId: number,
  ): Promise<UserProjectRole> {
    const existing = await this.findOneBy({ userId, projectId });
    if (existing) {
      return this.updateOne(existing.id, { roleId });
    }
    return this.createOne({ userId, projectId, roleId });
  }

  public async removeAssignment(
    userId: number,
    projectId: number,
  ): Promise<number> {
    return this.deleteAllBy({ userId, projectId });
  }

  private transformWithRoleName(row: any): UserProjectRoleWithRoleName {
    return {
      id: row.id,
      userId: row.user_id,
      projectId: row.project_id,
      roleId: row.role_id,
      createdAt: row.created_at,
      updatedAt: row.updated_at,
      roleName: row.role_name,
    };
  }
}
