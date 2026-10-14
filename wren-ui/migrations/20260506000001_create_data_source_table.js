/**
 * KDAPT multi-model refactor — extract the shared data source out of the
 * project table. After this and the follow-up migrations, the deployment
 * model is: 1 data_source ⇢ N model_set rows.
 *
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = function (knex) {
  return knex.schema.createTable('data_source', (table) => {
    table.increments('id').comment('ID');
    table
      .string('display_name')
      .notNullable()
      .comment('User-facing name for the data source');
    table
      .string('type')
      .notNullable()
      .comment('Datasource type: bigquery, postgres, oracle, mysql, ...');
    table
      .jsonb('connection_info')
      .nullable()
      .comment('Connection credentials and DSN for the data source');
    table
      .string('version')
      .nullable()
      .comment('Datasource version string (engine/runtime version)');
    table
      .string('sample_dataset')
      .nullable()
      .comment('Sample dataset name if this DS was created from a sample');
    table.timestamps(true, true);
  });
};

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.down = function (knex) {
  return knex.schema.dropTable('data_source');
};
