/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = async function up(knex) {
  await knex.schema.createTable('thread_settings', (table) => {
    table.increments('id').primary();
    table
      .integer('thread_id')
      .unsigned()
      .notNullable()
      .references('id')
      .inTable('thread')
      .onDelete('CASCADE')
      .onUpdate('CASCADE');

    table.string('type').notNullable().defaultTo('DEFAULT');
    table.boolean('pinned').notNullable().defaultTo(false);
    table.boolean('archived').notNullable().defaultTo(false);
    table.jsonb('tags').nullable();

    table.boolean('cache_enabled').notNullable().defaultTo(false);
    table.string('schedule_frequency').nullable();
    table.string('schedule_timezone').nullable();
    table.string('schedule_cron').nullable();
    table.timestamp('next_scheduled_at').nullable();

    table.timestamps(true, true);

    table.unique(['thread_id']);
    table.index(['type']);
    table.index(['archived']);
    table.index(['pinned']);
    table.index(['cache_enabled']);
  });

  // backfill defaults for existing threads
  const threadIds = await knex('thread').select('id');
  if (threadIds && threadIds.length > 0) {
    const rows = threadIds.map(({ id }) => ({
      thread_id: id,
      type: 'DEFAULT',
      pinned: false,
      archived: false,
      tags: null,
      cache_enabled: false,
      schedule_frequency: null,
      schedule_timezone: null,
      schedule_cron: null,
      next_scheduled_at: null,
    }));
    // Insert in batches to avoid parameter limits
    const chunkSize = 100;
    for (let i = 0; i < rows.length; i += chunkSize) {
      // eslint-disable-next-line no-await-in-loop
      await knex.batchInsert(
        'thread_settings',
        rows.slice(i, i + chunkSize),
        chunkSize,
      );
    }
  }
};

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.down = async function down(knex) {
  await knex.schema.dropTableIfExists('thread_settings');
};
