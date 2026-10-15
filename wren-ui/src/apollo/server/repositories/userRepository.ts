import { Knex } from 'knex';
import { BaseRepository, IBasicRepository } from './baseRepository';

export type UserStatus = 'ACTIVE' | 'DISABLED';

export interface User {
  id: number;
  externalId: string;
  email: string;
  fullName?: string;
  isAdmin: boolean;
  lastActiveProjectId?: number | null;
  status: UserStatus;
  createdAt?: string;
  updatedAt?: string;
}

export interface IUserRepository extends IBasicRepository<User> {
  findByExternalId(externalId: string): Promise<User | null>;
  findByEmail(email: string): Promise<User | null>;
  upsertFromAuth(profile: {
    externalId: string;
    email: string;
    fullName?: string | null;
    isAdmin: boolean;
  }): Promise<User>;
}

export class UserRepository
  extends BaseRepository<User>
  implements IUserRepository
{
  constructor(knexPg: Knex) {
    super({ knexPg, tableName: 'user' });
  }

  public async findByExternalId(externalId: string): Promise<User | null> {
    return this.findOneBy({ externalId });
  }

  public async findByEmail(email: string): Promise<User | null> {
    return this.findOneBy({ email });
  }

  public async upsertFromAuth(profile: {
    externalId: string;
    email: string;
    fullName?: string | null;
    isAdmin: boolean;
  }): Promise<User> {
    const existing = await this.findByExternalId(profile.externalId);
    if (existing) {
      // Mirror canonical fields back from Kdapt-Auth — they're the source
      // of truth for email and admin flag. Skip the write when unchanged.
      if (
        existing.email === profile.email &&
        Boolean(existing.isAdmin) === profile.isAdmin &&
        (profile.fullName == null || existing.fullName === profile.fullName)
      ) {
        return existing;
      }
      return this.updateOne(existing.id, {
        email: profile.email,
        fullName: profile.fullName ?? existing.fullName,
        isAdmin: profile.isAdmin,
      });
    }
    return this.createOne({
      externalId: profile.externalId,
      email: profile.email,
      fullName: profile.fullName ?? undefined,
      isAdmin: profile.isAdmin,
      status: 'ACTIVE',
    });
  }
}
