/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = async function (knex) {
  await knex.schema.createTable('saved_report', (table) => {
    table.increments('id').primary();
    table.integer('project_id').notNullable().comment('Reference to project.id');
    table.string('name').notNullable().comment('User-defined display name for this report');
    table.text('description').nullable().comment('Optional subtitle / description');
    table
      .integer('thread_response_id')
      .notNullable()
      .comment('Reference to thread_response.id — source of SQL and chart definitions');
    table
      .integer('template_id')
      .notNullable()
      .comment('Reference to report_template.id used to render this report');

    table.foreign('project_id').references('id').inTable('project').onDelete('CASCADE');
    table
      .foreign('thread_response_id')
      .references('id')
      .inTable('thread_response')
      .onDelete('CASCADE');
    table
      .foreign('template_id')
      .references('id')
      .inTable('report_template')
      .onDelete('RESTRICT');

    table.index(['project_id']);
    table.timestamps(true, true);
  });
};

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.down = function (knex) {
  return knex.schema.dropTableIfExists('saved_report');
};
