/**
 * KDAPT multi-model refactor — Phase 0 (additive only).
 *
 * Add a `data_source_id` FK to project so multiple ModelSets can share one
 * data source. We deliberately DO NOT drop the existing `type`,
 * `connection_info`, `version`, or `sample_dataset` columns from `project`
 * in this migration — the existing codebase still reads them. Phase 1's
 * refactor moves callers off those columns; a follow-up cleanup migration
 * drops them once nothing reads them anymore.
 *
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = function (knex) {
  return knex.schema.alterTable('project', (table) => {
    table
      .integer('data_source_id')
      .nullable()
      .references('id')
      .inTable('data_source')
      .onDelete('CASCADE')
      .comment('FK to data_source.id — the shared connection this MS uses');
  });
};

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.down = function (knex) {
  return knex.schema.alterTable('project', (table) => {
    table.dropColumn('data_source_id');
  });
};
