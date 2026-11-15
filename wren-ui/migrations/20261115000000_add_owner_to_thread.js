/**
 * Thread ownership for role-based access: the creator (or an admin) may
 * rename or delete a thread. Threads created before this migration keep a
 * null owner and are managed by admins only.
 *
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = async function (knex) {
  await knex.schema.alterTable('thread', (table) => {
    table
      .integer('created_by_user_id')
      .nullable()
      .references('id')
      .inTable('user')
      .onDelete('SET NULL');
  });
};

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.down = async function (knex) {
  await knex.schema.alterTable('thread', (table) => {
    table.dropColumn('created_by_user_id');
  });
};
