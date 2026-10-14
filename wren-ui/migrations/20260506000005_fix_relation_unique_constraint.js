/**
 * KDAPT multi-model refactor — relation.name had a global UNIQUE constraint,
 * which breaks when two ModelSets each define a relation with the same name
 * (e.g. both have a "customer_orders" relation). Switch to a composite
 * UNIQUE on (project_id, name) so names only need to be unique per project.
 *
 * NB: column is still called `project_id` after Phase 0; it gets renamed to
 * `model_set_id` in a Phase 1 cleanup migration once all callers are updated.
 *
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = async function (knex) {
  const client = knex.client.config.client;

  if (client === 'sqlite3' || client === 'better-sqlite3') {
    // SQLite cannot drop an inline-declared UNIQUE constraint without
    // rebuilding the table. Recreate without the global unique on `name`,
    // preserving the composite unique on (project_id, name).
    await knex.raw(`
      CREATE TABLE relation_new (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER,
        name VARCHAR(255),
        join_type VARCHAR(255),
        from_column_id INTEGER,
        to_column_id INTEGER,
        properties TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (project_id, name)
      );
    `);
    await knex.raw(`
      INSERT INTO relation_new
        (id, project_id, name, join_type, from_column_id, to_column_id, properties, created_at, updated_at)
      SELECT
        id, project_id, name, join_type, from_column_id, to_column_id, properties, created_at, updated_at
      FROM relation;
    `);
    await knex.raw('DROP TABLE relation;');
    await knex.raw('ALTER TABLE relation_new RENAME TO relation;');
  } else {
    // PG / MySQL — drop the old unique, add the composite one
    await knex.schema.alterTable('relation', (table) => {
      table.dropUnique(['name']);
      table.unique(['project_id', 'name'], {
        indexName: 'relation_project_id_name_unique',
      });
    });
  }
};

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.down = async function (knex) {
  const client = knex.client.config.client;
  if (client === 'sqlite3' || client === 'better-sqlite3') {
    await knex.raw('DROP INDEX IF EXISTS relation_project_id_name_unique;');
    await knex.schema.alterTable('relation', (table) => {
      table.unique(['name']);
    });
  } else {
    await knex.schema.alterTable('relation', (table) => {
      table.dropUnique(['project_id', 'name'], {
        indexName: 'relation_project_id_name_unique',
      });
      table.unique(['name']);
    });
  }
};
