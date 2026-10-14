/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = async function (knex) {
  await knex.schema.createTable('saved_drill_down', (table) => {
    table.increments('id').primary();
    table
      .integer('project_id')
      .notNullable()
      .comment('Reference to project.id');
    table
      .string('name')
      .notNullable()
      .comment('User-defined display name for this Drill Down');
    table
      .text('description')
      .nullable()
      .comment('Optional subtitle / description');
    table
      .integer('thread_response_id')
      .notNullable()
      .comment(
        'Reference to thread_response.id — source of SQL; AI pivot suggestion is regenerated against latest data on each recall',
      );
    table
      .jsonb('pivot_config')
      .notNullable()
      .comment(
        'User-saved pivot snapshot: { rows, cols, values: [{field, aggregation}], totals }. Restored on recall, overrides AI suggested_pivot_config.',
      );
    table
      .jsonb('drill_stack')
      .nullable()
      .comment(
        'User-saved drill path: [{ dimensionKey, filterValue, label }]. Restored on recall.',
      );
    table
      .integer('rows_per_page')
      .nullable()
      .comment(
        'User-saved rows-per-page; null = use the renderer default (50).',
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
  return knex.schema.dropTableIfExists('saved_drill_down');
};
