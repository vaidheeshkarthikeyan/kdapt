/**
 * KDAPT multi-model refactor — auth & RBAC tables.
 *
 * Tables created:
 *   user                — accounts (email/password to start, SSO later)
 *   role                — built-in: ADMIN, EDITOR, VIEWER
 *   user_project_role   — per-Project role assignment (Project = ModelSet
 *                         in user-facing parlance; column kept as
 *                         project_id for Phase 0 schema consistency)
 *   session             — JWT session tracking for revocation
 *
 * Also adds nullable `created_by_user_id` audit columns to artifacts
 * worth tracking ownership on (project, dashboard, saved_report,
 * saved_full_report). Nullable so anonymous mode (no auth required)
 * still writes rows with a null owner.
 *
 * Identity is centrally owned by the Kdapt-Auth service; this `user`
 * table is the read-side projection wren-ui needs to enforce RBAC and
 * display owners locally.
 *
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = async function (knex) {
  await knex.schema.createTable('user', (table) => {
    table.increments('id').comment('Local ID');
    table
      .string('external_id')
      .notNullable()
      .unique()
      .comment('Stable identifier from Kdapt-Auth (UUID)');
    table.string('email').notNullable().unique();
    table.string('full_name').nullable();
    table
      .boolean('is_admin')
      .notNullable()
      .defaultTo(false)
      .comment('System-level admin: can manage users/roles globally');
    table
      .integer('last_active_project_id')
      .nullable()
      .references('id')
      .inTable('project')
      .onDelete('SET NULL')
      .comment('Last ModelSet (project) the user opened — restored on next login');
    table
      .string('status')
      .notNullable()
      .defaultTo('ACTIVE')
      .comment('ACTIVE | DISABLED');
    table.timestamps(true, true);
  });

  await knex.schema.createTable('role', (table) => {
    table.increments('id').comment('ID');
    table
      .string('name')
      .notNullable()
      .unique()
      .comment('ADMIN | EDITOR | VIEWER (or custom)');
    table.string('description').nullable();
    table.boolean('is_built_in').notNullable().defaultTo(false);
    table.timestamps(true, true);
  });

  await knex.schema.createTable('user_project_role', (table) => {
    table.increments('id').comment('ID');
    table
      .integer('user_id')
      .notNullable()
      .references('id')
      .inTable('user')
      .onDelete('CASCADE');
    table
      .integer('project_id')
      .notNullable()
      .references('id')
      .inTable('project')
      .onDelete('CASCADE');
    table
      .integer('role_id')
      .notNullable()
      .references('id')
      .inTable('role')
      .onDelete('RESTRICT');
    table.timestamps(true, true);
    table.unique(['user_id', 'project_id'], {
      indexName: 'user_project_role_unique',
    });
  });

  await knex.schema.createTable('session', (table) => {
    table.increments('id').comment('ID');
    table
      .integer('user_id')
      .notNullable()
      .references('id')
      .inTable('user')
      .onDelete('CASCADE');
    table
      .string('jwt_id')
      .notNullable()
      .unique()
      .comment('JTI claim from the issued JWT — for revocation');
    table.dateTime('expires_at').notNullable();
    table.dateTime('revoked_at').nullable();
    table.timestamps(true, true);
  });

  // Ownership audit columns (nullable — anonymous writes allowed for now)
  await knex.schema.alterTable('project', (table) => {
    table
      .integer('created_by_user_id')
      .nullable()
      .references('id')
      .inTable('user')
      .onDelete('SET NULL');
  });
  await knex.schema.alterTable('dashboard', (table) => {
    table
      .integer('created_by_user_id')
      .nullable()
      .references('id')
      .inTable('user')
      .onDelete('SET NULL');
  });
  if (await knex.schema.hasTable('saved_report')) {
    await knex.schema.alterTable('saved_report', (table) => {
      table
        .integer('created_by_user_id')
        .nullable()
        .references('id')
        .inTable('user')
        .onDelete('SET NULL');
    });
  }
  if (await knex.schema.hasTable('saved_full_report')) {
    await knex.schema.alterTable('saved_full_report', (table) => {
      table
        .integer('created_by_user_id')
        .nullable()
        .references('id')
        .inTable('user')
        .onDelete('SET NULL');
    });
  }

  await knex('role').insert([
    {
      name: 'ADMIN',
      description:
        'Full access — manage tables, users, roles, and all artifacts in this Model',
      is_built_in: true,
    },
    {
      name: 'MODELER',
      description:
        'Edit Tables, relationships, and the semantic model (MDL) for this Model',
      is_built_in: true,
    },
    {
      name: 'ANALYST',
      description: 'Create and edit threads, dashboards, and reports',
      is_built_in: true,
    },
    {
      name: 'EXPLORER',
      description: 'Read-only access — view threads, dashboards, and reports',
      is_built_in: true,
    },
  ]);
};

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.down = async function (knex) {
  if (await knex.schema.hasTable('saved_full_report')) {
    await knex.schema.alterTable('saved_full_report', (table) => {
      table.dropColumn('created_by_user_id');
    });
  }
  if (await knex.schema.hasTable('saved_report')) {
    await knex.schema.alterTable('saved_report', (table) => {
      table.dropColumn('created_by_user_id');
    });
  }
  await knex.schema.alterTable('dashboard', (table) => {
    table.dropColumn('created_by_user_id');
  });
  await knex.schema.alterTable('project', (table) => {
    table.dropColumn('created_by_user_id');
  });
  await knex.schema.dropTableIfExists('session');
  await knex.schema.dropTableIfExists('user_project_role');
  await knex.schema.dropTableIfExists('role');
  await knex.schema.dropTableIfExists('user');
};
