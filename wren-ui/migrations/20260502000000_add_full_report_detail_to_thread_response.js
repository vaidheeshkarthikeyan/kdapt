/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = function (knex) {
  return knex.schema.alterTable('thread_response', (table) => {
    table
      .jsonb('full_report_detail')
      .nullable()
      .comment(
        'AI-generated structured answer + suggested groupings for the Full Report tab (computed against all rows, not the 500-row preview)',
      );
  });
};

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.down = function (knex) {
  return knex.schema.alterTable('thread_response', (table) => {
    table.dropColumn('full_report_detail');
  });
};
