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

import com.google.common.collect.ImmutableList;
import io.trino.sql.tree.Expression;
import io.wren.base.Utils;
import io.wren.base.WrenMDL;
import io.wren.base.dto.Column;
import io.wren.base.dto.Model;
import io.wren.base.dto.Relationable;
import io.wren.base.dto.Relationship;
import io.wren.base.sqlrewrite.analyzer.ExpressionRelationshipAnalyzer;
import io.wren.base.sqlrewrite.analyzer.ExpressionRelationshipInfo;

import java.util.Collection;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.function.Function;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static com.google.common.collect.ImmutableList.toImmutableList;
import static com.google.common.collect.ImmutableSet.toImmutableSet;
import static io.wren.base.sqlrewrite.Utils.parseExpression;
import static io.wren.base.sqlrewrite.Utils.parseQuery;
import static java.lang.String.format;
import static java.lang.String.join;
import static java.util.Objects.requireNonNull;
import static java.util.stream.Collectors.joining;
import static java.util.stream.Collectors.toSet;

public class ModelSqlRender
        extends RelationableSqlRender
{
    private final Set<String> requiredFields;

    public ModelSqlRender(Relationable relationable, WrenMDL mdl, Set<String> requiredFields)
    {
        super(relationable, mdl);
        this.requiredFields = requireNonNull(requiredFields);
    }

    public ModelSqlRender(Relationable relationable, WrenMDL mdl)
    {
        super(relationable, mdl);
        this.requiredFields = relationable.getColumns().stream().map(Column::getName).collect(toImmutableSet());
    }

    @Override
    protected String initRefSql(Relationable relationable)
    {
        Utils.checkArgument(relationable instanceof Model, "relationable must be model");
        Model model = (Model) relationable;
        if (model.getRefSql() != null) {
            return "(" + model.getRefSql() + ")";
        }
        else if (model.getBaseObject() != null) {
            return "(SELECT * FROM \"" + model.getBaseObject() + "\")";
        }
        else if (model.getTableReference() != null) {
            return model.getTableReference().toQualifiedName();
        }
        else {
            throw new IllegalArgumentException("cannot get reference sql from model");
        }
    }

    @Override
    public RelationInfo render()
    {
        requireNonNull(relationable, "model is null");
        if (relationable.getColumns().isEmpty()) {
            return new RelationInfo(relationable, Set.of(), parseQuery(refSql));
        }

        return render((Model) relationable);
    }

    @Override
    protected String getQuerySql(String selectItemsSql, String tableJoinsSql)
    {
        return format("SELECT %s FROM %s", selectItemsSql, tableJoinsSql);
    }

    @Override
    protected String getModelSubQuerySelectItemsExpression(Map<String, String> columnWithoutRelationships)
    {
        return columnWithoutRelationships.entrySet().stream()
                .map(e -> format("%s AS \"%s\"", e.getValue(), e.getKey()))
                .collect(joining(", "));
    }

    @Override
    protected String getSelectItemsExpression(Column column, Optional<String> relationalBase)
    {
        if (relationalBase.isPresent()) {
            return format("\"%s\".\"%s\" AS \"%s\"", relationalBase.get(), column.getName(), column.getName());
        }
        return format("\"%s\".\"%s\" AS \"%s\"", relationable.getName(), column.getName(), column.getName());
    }

    @Override
    protected void collectRelationship(Column column, Model baseModel)
    {
        Expression expression = parseExpression(column.getSqlExpression());
        Set<ExpressionRelationshipInfo> relationshipInfos = ExpressionRelationshipAnalyzer.getRelationships(expression, mdl, baseModel);
        if (column.isCalculated()) {
            if (!relationshipInfos.isEmpty()) {
                if (!requiredFields.contains(column.getName())) {
                    return;
                }
                CalculatedFieldRelationshipInfo calculatedFieldRelationshipInfo = new CalculatedFieldRelationshipInfo(column, relationshipInfos);
                calculatedRequiredRelationshipInfos.add(calculatedFieldRelationshipInfo);
                // Collect all required models in relationships
                requiredObjects.addAll(relationshipInfos.stream()
                        .map(ExpressionRelationshipInfo::getRelationships)
                        .flatMap(List::stream)
                        .map(Relationship::getModels)
                        .flatMap(List::stream)
                        .filter(modelName -> !modelName.equals(baseModel.getName()))
                        .collect(toSet()));

                // Add select items based on the type of column
                if (calculatedFieldRelationshipInfo.isAggregated()) {
                    selectItems.add(getSelectItemsExpression(column, Optional.of(calculatedFieldRelationshipInfo.getAlias())));
                }
                else {
                    selectItems.add(getSelectItemsExpression(column, Optional.of(getRelationableAlias(baseModel.getName()))));
                }
            }
            else {
                // calculated field without relationship
                selectItems.add(getSelectItemsExpression(column, Optional.empty()));
                calculatedScopeSelectItems.put(column.getName(), column.getSqlExpression());
            }
        }
        else {
            // normal column got from base model sql
            selectItems.add(getSelectItemsExpression(column, Optional.empty()));
            calculatedScopeSelectItems.put(column.getName(), format("\"%s\".\"%s\"", baseModel.getName(), column.getName()));
        }
    }

    @Override
    protected List<SubQueryJoinInfo> getCalculatedSubQuery(Model baseModel, List<CalculatedFieldRelationshipInfo> relationshipInfos)
    {
        ImmutableList.Builder<SubQueryJoinInfo> queries = ImmutableList.builder();
        queries.addAll(getToOneRelationshipsQuery(baseModel, relationshipInfos));
        queries.addAll(getToManyRelationshipsQuery(baseModel, relationshipInfos));
        return queries.build();
    }

    // only accept to-one relationship(s) in this method
    private List<SubQueryJoinInfo> getToOneRelationshipsQuery(Model baseModel, Collection<CalculatedFieldRelationshipInfo> relationshipInfos)
    {
        Set<CalculatedFieldRelationshipInfo> toOneRelationships = relationshipInfos.stream()
                .filter(relationshipInfo -> !relationshipInfo.isAggregated())
                .collect(toImmutableSet());

        if (toOneRelationships.isEmpty()) {
            return ImmutableList.of();
        }

        String requiredExpressions = toOneRelationships.stream()
                .map(info -> format("%s AS \"%s\"",
                        RelationshipRewriter.rewrite(
                                        info.getExpressionRelationshipInfo(),
                                        parseExpression(info.getColumn().getExpression().orElseThrow()))
                                .toString(),
                        info.getAlias()))
                .collect(joining(", "));

        List<Relationship> requiredRelationships = toOneRelationships.stream()
                .map(CalculatedFieldRelationshipInfo::getExpressionRelationshipInfo)
                .flatMap(Set::stream)
                .map(ExpressionRelationshipInfo::getRelationships)
                .flatMap(List::stream)
                .distinct()
                .collect(toImmutableList());
        String tableJoins = format("(%s) AS \"%s\" %s",
                getBaseModelSql(baseModel),
                baseModel.getName(),
                requiredRelationships.stream()
                        .map(relationship -> format(" LEFT JOIN \"%s\" ON %s", relationship.getModels().get(1), relationship.getQualifiedCondition()))
                        .collect(joining()));

        // Graceful behavior: if primary key is missing, skip generating to-one relationship queries
        if (baseModel.getPrimaryKey() == null) {
            System.err.println("[WREN WARNING] Model '" + baseModel.getName() + "' has no primary key. "
                    + "Skipping to-one relationship subqueries to keep engine running.");
            return ImmutableList.of();
        }

        Function<String, String> tableJoinCondition =
                (name) -> format("\"%s\".\"%s\" = \"%s\".\"%s\"", baseModel.getName(), baseModel.getPrimaryKey(), name, baseModel.getPrimaryKey());
        return ImmutableList.of(
                new SubQueryJoinInfo(
                        format("SELECT \"%s\".\"%s\", %s FROM (%s)",
                                baseModel.getName(),
                                baseModel.getPrimaryKey(),
                                requiredExpressions,
                                tableJoins),
                        getRelationableAlias(baseModel.getName()),
                        tableJoinCondition.apply(getRelationableAlias(baseModel.getName()))));
    }

    private RelationInfo render(Model baseModel)
    {
        requireNonNull(baseModel, "baseModel is null");
        relationable.getColumns().stream()
                .filter(column -> column.getRelationship().isEmpty() && column.getExpression().isEmpty())
                .forEach(column -> {
                    // normal column got from base model sql
                    selectItems.add(getSelectItemsExpression(column, Optional.empty()));
                    calculatedScopeSelectItems.put(column.getName(), format("\"%s\".\"%s\"", baseModel.getName(), column.getName()));
                });

        baseModel.getColumns().stream()
                .filter(column -> column.getRelationship().isEmpty() && column.getExpression().isPresent())
                .forEach(column -> collectRelationship(column, baseModel));
        String baseModelSql = getBaseModelSql(baseModel);
        String calculatedFieldsWithoutRelationship = getModelSubQuerySelectItemsExpression(calculatedScopeSelectItems);
        String calculatedSubQuery = format("""
                        (SELECT %s FROM (%s) AS "%s") AS "%s"
                        """,
                calculatedFieldsWithoutRelationship,
                baseModelSql,
                getRelationableAlias(baseModel.getName()),
                baseModel.getName());

        StringBuilder tableJoinsSql = new StringBuilder(calculatedSubQuery);
        if (!calculatedRequiredRelationshipInfos.isEmpty()) {
            tableJoinsSql.append(
                    getCalculatedSubQuery(baseModel, calculatedRequiredRelationshipInfos).stream()
                            .map(info -> format("LEFT JOIN (%s) AS \"%s\" ON %s", info.getSql(), info.getSubqueryAlias(), info.getJoinCriteria()))
                            .collect(joining("")));
        }
        tableJoinsSql.append("\n");

        return new RelationInfo(
                baseModel,
                requiredObjects,
                parseQuery(getQuerySql(join(", ", selectItems), tableJoinsSql.toString())));
    }

    // accept to-one relationship(s) and at least one to-many relationship in this method, and use group by model primary key
    // to aggregate the query result as to-many relationship could lead to duplicate rows. Here we didn't check if there
    // is an aggregation function or not, we should add aggregation function in expression to avoid sql syntax error.
    private List<SubQueryJoinInfo> getToManyRelationshipsQuery(Model baseModel, Collection<CalculatedFieldRelationshipInfo> relationshipInfos)
    {
        // Graceful behavior: if primary key is missing, skip generating to-many relationship queries
        if (baseModel.getPrimaryKey() == null) {
            System.err.println("[WREN WARNING] Model '" + baseModel.getName() + "' has no primary key. "
                    + "Skipping to-many (aggregated) relationship subqueries to keep engine running.");
            return ImmutableList.of();
        }

        return relationshipInfos.stream()
                .filter(CalculatedFieldRelationshipInfo::isAggregated)
                .map(relationshipInfo -> {
                    String requiredExpressions = format("%s AS \"%s\"",
                            RelationshipRewriter.rewrite(relationshipInfo.getExpressionRelationshipInfo(), parseExpression(relationshipInfo.getColumn().getSqlExpression())),
                            relationshipInfo.getAlias());

                    String tableJoins = format("(%s) AS \"%s\" %s",
                            getBaseModelSql(baseModel),
                            baseModel.getName(),
                            relationshipInfo.getExpressionRelationshipInfo().stream()
                                    .map(ExpressionRelationshipInfo::getRelationships)
                                    .flatMap(List::stream)
                                    .distinct()
                                    .map(relationship -> format(" LEFT JOIN \"%s\" ON %s", relationship.getModels().get(1), relationship.getQualifiedCondition()))
                                    .collect(joining()));

                    Function<String, String> tableJoinCondition =
                            (name) -> format("\"%s\".\"%s\" = \"%s\".\"%s\"", baseModel.getName(), baseModel.getPrimaryKey(), name, baseModel.getPrimaryKey());
                    return new SubQueryJoinInfo(
                            format("SELECT %s, %s FROM (%s) GROUP BY 1",
                                    format("\"%s\".\"%s\"", baseModel.getName(), baseModel.getPrimaryKey()),
                                    requiredExpressions,
                                    tableJoins),
                            relationshipInfo.getAlias(),
                            tableJoinCondition.apply(relationshipInfo.getAlias()));
                })
                .collect(toImmutableList());
    }

    private String getBaseModelSql(Model model)
    {
        String selectItems = model.getColumns().stream()
                .filter(column -> !column.isCalculated())
                .filter(column -> column.getRelationship().isEmpty())
                .map(column -> format("%s AS \"%s\"", column.getSqlExpression(), column.getName()))
                .collect(joining(", "));
        
        // Oracle compatibility: flatten nested SELECT patterns
        String flattenedRefSql = flattenNestedSelects(refSql);
        // If the reference SQL is a SELECT statement, ensure it is wrapped in parentheses
        String lower = flattenedRefSql == null ? "" : flattenedRefSql.trim().toLowerCase(Locale.ROOT);
        boolean isSelect = lower.startsWith("select");
        String fromSql = isSelect ? format("(%s)", flattenedRefSql) : flattenedRefSql;
        // Do not alias here; outer queries will alias the base model once to avoid duplicate aliases
        return format("SELECT %s FROM %s", selectItems, fromSql);
    }
    
    /**
     * Flatten nested SELECT statements for Oracle compatibility.
     * Converts patterns like (SELECT * FROM (SELECT ... FROM table)) to just the inner SELECT.
     * This prevents Oracle from failing on overly nested queries.
     */
    private String flattenNestedSelects(String sql)
    {
        if (sql == null || sql.trim().isEmpty()) {
            return sql;
        }
        
        String trimmed = sql.trim();
        
        // Pattern: (SELECT * FROM (innerQuery) alias) -> use innerQuery directly
        // This handles the most common case of unnecessary wrapper SELECTs
        if (trimmed.matches("(?is)^\\(\\s*SELECT\\s+\\*\\s+FROM\\s+\\(.*\\)\\s+AS\\s+\"?\\w+\"?\\s*\\)$")) {
            // Extract inner query
            int fromIndex = trimmed.toLowerCase(Locale.ROOT).indexOf("from");
            int openParen = trimmed.indexOf('(', fromIndex);
            if (openParen > 0) {
                // Find matching closing parenthesis
                int depth = 1;
                int closeParen = openParen + 1;
                while (closeParen < trimmed.length() && depth > 0) {
                    if (trimmed.charAt(closeParen) == '(') depth++;
                    else if (trimmed.charAt(closeParen) == ')') depth--;
                    closeParen++;
                }
                if (depth == 0) {
                    // Extract the inner query (without the outer parentheses)
                    String innerQuery = trimmed.substring(openParen + 1, closeParen - 1).trim();
                    // Recursively flatten in case there are multiple layers
                    return flattenNestedSelects(innerQuery);
                }
            }
        }
        
        // Pattern: (SELECT cols FROM (SELECT ... FROM table)) -> flatten if possible
        // Check if we have a simple subquery that can be flattened
        if (trimmed.startsWith("(") && trimmed.endsWith(")")) {
            String inner = trimmed.substring(1, trimmed.length() - 1).trim();
            // Only flatten if the inner part is a complete SELECT statement
            if (inner.toLowerCase(Locale.ROOT).startsWith("select") && !inner.toLowerCase(Locale.ROOT).contains("union")) {
                return flattenNestedSelects(inner);
            }
        }

        // Pattern: ((... ) AS "X") AS "X" -> remove redundant outer aliasing
        // This reduces duplicate alias layers that don't change semantics
        try {
            Pattern dupAlias = Pattern.compile("(?is)^\\(\\s*(.+?)\\s+AS\\s+\"?([A-Za-z0-9_]+)\"?\\s*\\)\\s+AS\\s+\"?\\2\"?\\s*$");
            Matcher m = dupAlias.matcher(trimmed);
            if (m.find()) {
                String innerWithAlias = m.group(1) + " AS \"" + m.group(2) + "\"";
                return flattenNestedSelects(innerWithAlias);
            }
        }
        catch (Exception ignored) {
            // best-effort, ignore regex issues
        }

        return sql;
    }
}
