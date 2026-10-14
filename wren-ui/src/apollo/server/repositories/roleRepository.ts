import { Knex } from 'knex';
import { BaseRepository, IBasicRepository } from './baseRepository';

export type RoleName = 'ADMIN' | 'MODELER' | 'ANALYST' | 'EXPLORER' | string;

export interface Role {
  id: number;
  name: RoleName;
  description?: string;
  isBuiltIn: boolean;
  createdAt?: string;
  updatedAt?: string;
}

export interface IRoleRepository extends IBasicRepository<Role> {
  findByName(name: RoleName): Promise<Role | null>;
}

export class RoleRepository
  extends BaseRepository<Role>
  implements IRoleRepository
{
  constructor(knexPg: Knex) {
    super({ knexPg, tableName: 'role' });
  }

  public async findByName(name: RoleName): Promise<Role | null> {
    return this.findOneBy({ name });
  }
}
