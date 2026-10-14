// Drill Down GraphQL operations:
// - DrillDownDetailParts fragment (local to this file's mutations; the
//   canonical CommonDrillDownDetail lives in home.ts for COMMON_RESPONSE)
// - 3 mutations on thread responses (generate / adjust / updateConfig)
// - SavedDrillDown CRUD (queries + 3 mutations)
//
// Note: this file is hand-authored. The companion `.generated.ts` (typed
// hooks via `useGenerateThreadResponseDrillDownMutation()` etc.) is
// produced by `yarn generate-gql`. Until that's run, components import
// the documents directly and pair them with the untyped `useMutation` /
// `useQuery` hooks from `@apollo/client`.

import { gql } from '@apollo/client';

export const COMMON_DRILL_DOWN_DETAIL = gql`
  fragment DrillDownDetailParts on ThreadResponseDrillDownDetail {
    queryId
    status
    error {
      code
      message
      shortMessage
      stacktrace
    }
    rowCount
    truncated
    aggregatesSummary
    suggestedPivotConfig
    reasoning
    description
    pivotConfig
    drillStack
  }
`;

// ── Thread-response mutations ──────────────────────────────────────────

// Returns a ThreadResponse; the home page's existing thread-response
// poller picks up drill_down_detail updates via the COMMON_RESPONSE
// fragment (which now includes drillDownDetail).
export const GENERATE_THREAD_RESPONSE_DRILL_DOWN = gql`
  mutation GenerateThreadResponseDrillDown($responseId: Int!) {
    generateThreadResponseDrillDown(responseId: $responseId) {
      id
      drillDownDetail {
        ...DrillDownDetailParts
      }
    }
  }
  ${COMMON_DRILL_DOWN_DETAIL}
`;

export const ADJUST_THREAD_RESPONSE_DRILL_DOWN = gql`
  mutation AdjustThreadResponseDrillDown(
    $responseId: Int!
    $data: AdjustDrillDownInput!
  ) {
    adjustThreadResponseDrillDown(responseId: $responseId, data: $data) {
      id
      drillDownDetail {
        ...DrillDownDetailParts
      }
    }
  }
  ${COMMON_DRILL_DOWN_DETAIL}
`;

// Pure DB write — no AI call. Used for config-panel edits, drill-into-row
// clicks, breadcrumb pops. The home page's threadResponse poller will
// catch the updated detail on its next tick; no need to subscribe.
export const UPDATE_THREAD_RESPONSE_DRILL_DOWN_CONFIG = gql`
  mutation UpdateThreadResponseDrillDownConfig(
    $responseId: Int!
    $pivotConfig: JSON!
    $drillStack: JSON
  ) {
    updateThreadResponseDrillDownConfig(
      responseId: $responseId
      pivotConfig: $pivotConfig
      drillStack: $drillStack
    ) {
      id
      drillDownDetail {
        ...DrillDownDetailParts
      }
    }
  }
  ${COMMON_DRILL_DOWN_DETAIL}
`;

// Pure DB write — no AI call. Seeds a FINISHED drill_down_detail from a
// saved drill-down's pivotConfig + drillStack so opening a saved view does
// NOT re-run the LLM pivot-suggestion pipeline.
export const RESTORE_THREAD_RESPONSE_DRILL_DOWN = gql`
  mutation RestoreThreadResponseDrillDown(
    $responseId: Int!
    $pivotConfig: JSON!
    $drillStack: JSON
  ) {
    restoreThreadResponseDrillDown(
      responseId: $responseId
      pivotConfig: $pivotConfig
      drillStack: $drillStack
    ) {
      id
      drillDownDetail {
        ...DrillDownDetailParts
      }
    }
  }
  ${COMMON_DRILL_DOWN_DETAIL}
`;

// ── Saved Drill Down CRUD ──────────────────────────────────────────────

export const COMMON_SAVED_DRILL_DOWN = gql`
  fragment CommonSavedDrillDown on SavedDrillDown {
    id
    projectId
    name
    description
    threadResponseId
    pivotConfig
    drillStack
    rowsPerPage
    createdAt
    updatedAt
  }
`;

export const SAVED_DRILL_DOWNS = gql`
  query SavedDrillDowns {
    savedDrillDowns {
      ...CommonSavedDrillDown
    }
  }
  ${COMMON_SAVED_DRILL_DOWN}
`;

export const SAVED_DRILL_DOWN = gql`
  query SavedDrillDown($where: SavedDrillDownWhereInput!) {
    savedDrillDown(where: $where) {
      ...CommonSavedDrillDown
    }
  }
  ${COMMON_SAVED_DRILL_DOWN}
`;

export const CREATE_SAVED_DRILL_DOWN = gql`
  mutation CreateSavedDrillDown($data: CreateSavedDrillDownInput!) {
    createSavedDrillDown(data: $data) {
      ...CommonSavedDrillDown
    }
  }
  ${COMMON_SAVED_DRILL_DOWN}
`;

export const UPDATE_SAVED_DRILL_DOWN = gql`
  mutation UpdateSavedDrillDown(
    $where: SavedDrillDownWhereInput!
    $data: UpdateSavedDrillDownInput!
  ) {
    updateSavedDrillDown(where: $where, data: $data) {
      ...CommonSavedDrillDown
    }
  }
  ${COMMON_SAVED_DRILL_DOWN}
`;

export const DELETE_SAVED_DRILL_DOWN = gql`
  mutation DeleteSavedDrillDown($where: SavedDrillDownWhereInput!) {
    deleteSavedDrillDown(where: $where)
  }
`;
