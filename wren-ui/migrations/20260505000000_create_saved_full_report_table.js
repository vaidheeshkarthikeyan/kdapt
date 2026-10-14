/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = async function (knex) {
  await knex.schema.createTable('saved_full_report', (table) => {
    table.increments('id').primary();
    table
      .integer('project_id')
      .notNullable()
      .comment('Reference to project.id');
    table
      .string('name')
      .notNullable()
      .comment('User-defined display name for this Full Report');
    table.text('description').nullable().comment('Optional subtitle / description');
    table
      .integer('thread_response_id')
      .notNullable()
      .comment(
        'Reference to thread_response.id — source of SQL; AI structured answer is regenerated against latest data on each recall',
      );
    table
      .jsonb('group_by_config')
      .nullable()
      .comment(
        'User-saved grouping snapshot: { groupBy: string[], subtotalColumns: string[] }. Restored on recall, overrides AI suggested_groupings.',
      );
    table
      .integer('rows_per_page')
      .nullable()
      .comment(
        'User-saved rows-per-page; null = use the renderer default (40 on screen, 25 in PDF).',
      );

    table
      .foreign('project_id')
      .references('id')
      .inTable('project')
      .onDelete('CASCADE');
    table
      .foreign('thread_response_id')
      .references('id')
      .inTable('thread_response')
      .onDelete('CASCADE');

    table.index(['project_id']);
    table.timestamps(true, true);
  });
};

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.down = function (knex) {
  return knex.schema.dropTableIfExists('saved_full_report');
};
