/**
 * Adds `custom_expression` to model_column so a calculated field can hold a
 * raw SQL expression (Custom Expression mode in the UI), instead of being
 * limited to the built-in function picker (`aggregation` + `lineage`).
 *
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = async function (knex) {
  const has = await knex.schema.hasColumn('model_column', 'custom_expression');
  if (!has) {
    await knex.schema.alterTable('model_column', (table) => {
      table
        .text('custom_expression')
        .comment(
          'Raw SQL expression for a calculated field in Custom Expression mode. ' +
            'When set, this overrides the aggregation/lineage-derived expression in MDL.',
        )
        .nullable();
    });
  }
};

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.down = async function (knex) {
  const has = await knex.schema.hasColumn('model_column', 'custom_expression');
  if (has) {
    await knex.schema.alterTable('model_column', (table) => {
      table.dropColumn('custom_expression');
    });
  }
};
