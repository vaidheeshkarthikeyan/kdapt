/*
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

package io.wren.base.sqlrewrite;

import io.trino.sql.tree.Statement;
import org.testng.annotations.Test;

import static io.wren.base.sqlrewrite.Utils.parseSql;
import static org.assertj.core.api.Assertions.assertThat;

/**
 * Test suite to verify Oracle SQL FETCH syntax is supported by the Trino parser
 */
public class TestOracleFetchSyntax
{
    @Test
    public void testSimpleFetchFirst()
    {
        String sql = "SELECT * FROM \"TABLE\" FETCH FIRST 10 ROWS ONLY";
        Statement stmt = parseSql(sql);
        assertThat(stmt).isNotNull();
        System.out.println("✓ Simple FETCH FIRST syntax works");
    }

    @Test
    public void testFetchNext()
    {
        String sql = "SELECT * FROM \"TABLE\" FETCH NEXT 5 ROWS ONLY";
        Statement stmt = parseSql(sql);
        assertThat(stmt).isNotNull();
        System.out.println("✓ FETCH NEXT syntax works");
    }

    @Test
    public void testFetchWithOrderBy()
    {
        String sql = "SELECT * FROM \"TABLE\" ORDER BY \"ID\" FETCH FIRST 10 ROWS ONLY";
        Statement stmt = parseSql(sql);
        assertThat(stmt).isNotNull();
        System.out.println("✓ FETCH with ORDER BY works");
    }

    @Test
    public void testOffsetWithFetch()
    {
        String sql = "SELECT * FROM \"TABLE\" ORDER BY \"ID\" OFFSET 5 ROWS FETCH NEXT 10 ROWS ONLY";
        Statement stmt = parseSql(sql);
        assertThat(stmt).isNotNull();
        System.out.println("✓ OFFSET with FETCH works");
    }

    @Test
    public void testFetchWithTies()
    {
        String sql = "SELECT * FROM \"TABLE\" ORDER BY \"ID\" FETCH FIRST 10 ROWS WITH TIES";
        Statement stmt = parseSql(sql);
        assertThat(stmt).isNotNull();
        System.out.println("✓ FETCH WITH TIES works");
    }

    @Test
    public void testOracleStyleQuotedIdentifiers()
    {
        String sql = "SELECT \"COLUMN1\", \"COLUMN2\" FROM \"SCHEMA\".\"TABLE\" " +
                     "WHERE \"COLUMN1\" > 100 " +
                     "ORDER BY \"COLUMN2\" DESC " +
                     "FETCH FIRST 20 ROWS ONLY";
        Statement stmt = parseSql(sql);
        assertThat(stmt).isNotNull();
        System.out.println("✓ Oracle-style quoted identifiers with FETCH works");
    }

    @Test
    public void testComplexOracleQuery()
    {
        String sql = "SELECT " +
                     "  \"l\".\"NAME\" \"location_name\", " +
                     "  AVG(\"gc\".\"CHECKTOTAL\") \"average_check\" " +
                     "FROM " +
                     "  \"LOCATION_ACTIVITY_DB\".\"LOCATION_HIERARCHY_ITEM\" \"l\" " +
                     "INNER JOIN \"LOCATION_ACTIVITY_DB\".\"GUEST_CHECK\" \"gc\" " +
                     "  ON (\"l\".\"LOCATIONID\" = \"gc\".\"LOCATIONID\") " +
                     "WHERE \"gc\".\"CLOSEDATETIME\" >= TIMESTAMP '2024-01-01 00:00:00' " +
                     "GROUP BY \"l\".\"NAME\" " +
                     "ORDER BY \"average_check\" DESC " +
                     "FETCH FIRST 10 ROWS ONLY";
        Statement stmt = parseSql(sql);
        assertThat(stmt).isNotNull();
        System.out.println("✓ Complex Oracle query with FETCH works");
    }

    @Test
    public void testLimitSyntaxStillWorks()
    {
        // Verify LIMIT syntax still works (for backwards compatibility)
        String sql = "SELECT * FROM \"TABLE\" ORDER BY \"ID\" LIMIT 10";
        Statement stmt = parseSql(sql);
        assertThat(stmt).isNotNull();
        System.out.println("✓ LIMIT syntax still works");
    }

    @Test
    public void testOffsetLimitSyntax()
    {
        // Verify OFFSET...LIMIT syntax works
        String sql = "SELECT * FROM \"TABLE\" ORDER BY \"ID\" OFFSET 5 LIMIT 10";
        Statement stmt = parseSql(sql);
        assertThat(stmt).isNotNull();
        System.out.println("✓ OFFSET...LIMIT syntax works");
    }
}
