import * as Types from './__types__';

import { gql } from '@apollo/client';
import * as Apollo from '@apollo/client';
const defaultOptions = {} as const;
export type DrillDownDetailPartsFragment = { __typename?: 'ThreadResponseDrillDownDetail', queryId?: string | null, status: Types.DrillDownStatus, rowCount?: number | null, truncated?: boolean | null, aggregatesSummary?: any | null, suggestedPivotConfig?: any | null, reasoning?: string | null, description?: string | null, pivotConfig?: any | null, drillStack?: any | null, error?: { __typename?: 'Error', code?: string | null, message?: string | null, shortMessage?: string | null, stacktrace?: Array<string | null> | null } | null };

export type GenerateThreadResponseDrillDownMutationVariables = Types.Exact<{
  responseId: Types.Scalars['Int'];
}>;


export type GenerateThreadResponseDrillDownMutation = { __typename?: 'Mutation', generateThreadResponseDrillDown: { __typename?: 'ThreadResponse', id: number, drillDownDetail?: { __typename?: 'ThreadResponseDrillDownDetail', queryId?: string | null, status: Types.DrillDownStatus, rowCount?: number | null, truncated?: boolean | null, aggregatesSummary?: any | null, suggestedPivotConfig?: any | null, reasoning?: string | null, description?: string | null, pivotConfig?: any | null, drillStack?: any | null, error?: { __typename?: 'Error', code?: string | null, message?: string | null, shortMessage?: string | null, stacktrace?: Array<string | null> | null } | null } | null } };

export type AdjustThreadResponseDrillDownMutationVariables = Types.Exact<{
  responseId: Types.Scalars['Int'];
  data: Types.AdjustDrillDownInput;
}>;


export type AdjustThreadResponseDrillDownMutation = { __typename?: 'Mutation', adjustThreadResponseDrillDown: { __typename?: 'ThreadResponse', id: number, drillDownDetail?: { __typename?: 'ThreadResponseDrillDownDetail', queryId?: string | null, status: Types.DrillDownStatus, rowCount?: number | null, truncated?: boolean | null, aggregatesSummary?: any | null, suggestedPivotConfig?: any | null, reasoning?: string | null, description?: string | null, pivotConfig?: any | null, drillStack?: any | null, error?: { __typename?: 'Error', code?: string | null, message?: string | null, shortMessage?: string | null, stacktrace?: Array<string | null> | null } | null } | null } };

export type UpdateThreadResponseDrillDownConfigMutationVariables = Types.Exact<{
  responseId: Types.Scalars['Int'];
  pivotConfig: Types.Scalars['JSON'];
  drillStack?: Types.InputMaybe<Types.Scalars['JSON']>;
}>;


export type UpdateThreadResponseDrillDownConfigMutation = { __typename?: 'Mutation', updateThreadResponseDrillDownConfig: { __typename?: 'ThreadResponse', id: number, drillDownDetail?: { __typename?: 'ThreadResponseDrillDownDetail', queryId?: string | null, status: Types.DrillDownStatus, rowCount?: number | null, truncated?: boolean | null, aggregatesSummary?: any | null, suggestedPivotConfig?: any | null, reasoning?: string | null, description?: string | null, pivotConfig?: any | null, drillStack?: any | null, error?: { __typename?: 'Error', code?: string | null, message?: string | null, shortMessage?: string | null, stacktrace?: Array<string | null> | null } | null } | null } };

export type RestoreThreadResponseDrillDownMutationVariables = Types.Exact<{
  responseId: Types.Scalars['Int'];
  pivotConfig: Types.Scalars['JSON'];
  drillStack?: Types.InputMaybe<Types.Scalars['JSON']>;
}>;


export type RestoreThreadResponseDrillDownMutation = { __typename?: 'Mutation', restoreThreadResponseDrillDown: { __typename?: 'ThreadResponse', id: number, drillDownDetail?: { __typename?: 'ThreadResponseDrillDownDetail', queryId?: string | null, status: Types.DrillDownStatus, rowCount?: number | null, truncated?: boolean | null, aggregatesSummary?: any | null, suggestedPivotConfig?: any | null, reasoning?: string | null, description?: string | null, pivotConfig?: any | null, drillStack?: any | null, error?: { __typename?: 'Error', code?: string | null, message?: string | null, shortMessage?: string | null, stacktrace?: Array<string | null> | null } | null } | null } };

export type CommonSavedDrillDownFragment = { __typename?: 'SavedDrillDown', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, pivotConfig: any, drillStack?: any | null, rowsPerPage?: number | null, createdAt: string, updatedAt: string };

export type SavedDrillDownsQueryVariables = Types.Exact<{ [key: string]: never; }>;


export type SavedDrillDownsQuery = { __typename?: 'Query', savedDrillDowns: Array<{ __typename?: 'SavedDrillDown', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, pivotConfig: any, drillStack?: any | null, rowsPerPage?: number | null, createdAt: string, updatedAt: string }> };

export type SavedDrillDownQueryVariables = Types.Exact<{
  where: Types.SavedDrillDownWhereInput;
}>;


export type SavedDrillDownQuery = { __typename?: 'Query', savedDrillDown: { __typename?: 'SavedDrillDown', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, pivotConfig: any, drillStack?: any | null, rowsPerPage?: number | null, createdAt: string, updatedAt: string } };

export type CreateSavedDrillDownMutationVariables = Types.Exact<{
  data: Types.CreateSavedDrillDownInput;
}>;


export type CreateSavedDrillDownMutation = { __typename?: 'Mutation', createSavedDrillDown: { __typename?: 'SavedDrillDown', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, pivotConfig: any, drillStack?: any | null, rowsPerPage?: number | null, createdAt: string, updatedAt: string } };

export type UpdateSavedDrillDownMutationVariables = Types.Exact<{
  where: Types.SavedDrillDownWhereInput;
  data: Types.UpdateSavedDrillDownInput;
}>;


export type UpdateSavedDrillDownMutation = { __typename?: 'Mutation', updateSavedDrillDown: { __typename?: 'SavedDrillDown', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, pivotConfig: any, drillStack?: any | null, rowsPerPage?: number | null, createdAt: string, updatedAt: string } };

export type DeleteSavedDrillDownMutationVariables = Types.Exact<{
  where: Types.SavedDrillDownWhereInput;
}>;


export type DeleteSavedDrillDownMutation = { __typename?: 'Mutation', deleteSavedDrillDown: boolean };

export const DrillDownDetailPartsFragmentDoc = gql`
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
export const CommonSavedDrillDownFragmentDoc = gql`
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
export const GenerateThreadResponseDrillDownDocument = gql`
    mutation GenerateThreadResponseDrillDown($responseId: Int!) {
  generateThreadResponseDrillDown(responseId: $responseId) {
    id
    drillDownDetail {
      ...DrillDownDetailParts
    }
  }
}
    ${DrillDownDetailPartsFragmentDoc}`;
export type GenerateThreadResponseDrillDownMutationFn = Apollo.MutationFunction<GenerateThreadResponseDrillDownMutation, GenerateThreadResponseDrillDownMutationVariables>;

/**
 * __useGenerateThreadResponseDrillDownMutation__
 *
 * To run a mutation, you first call `useGenerateThreadResponseDrillDownMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useGenerateThreadResponseDrillDownMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [generateThreadResponseDrillDownMutation, { data, loading, error }] = useGenerateThreadResponseDrillDownMutation({
 *   variables: {
 *      responseId: // value for 'responseId'
 *   },
 * });
 */
export function useGenerateThreadResponseDrillDownMutation(baseOptions?: Apollo.MutationHookOptions<GenerateThreadResponseDrillDownMutation, GenerateThreadResponseDrillDownMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<GenerateThreadResponseDrillDownMutation, GenerateThreadResponseDrillDownMutationVariables>(GenerateThreadResponseDrillDownDocument, options);
      }
export type GenerateThreadResponseDrillDownMutationHookResult = ReturnType<typeof useGenerateThreadResponseDrillDownMutation>;
export type GenerateThreadResponseDrillDownMutationResult = Apollo.MutationResult<GenerateThreadResponseDrillDownMutation>;
export type GenerateThreadResponseDrillDownMutationOptions = Apollo.BaseMutationOptions<GenerateThreadResponseDrillDownMutation, GenerateThreadResponseDrillDownMutationVariables>;
export const AdjustThreadResponseDrillDownDocument = gql`
    mutation AdjustThreadResponseDrillDown($responseId: Int!, $data: AdjustDrillDownInput!) {
  adjustThreadResponseDrillDown(responseId: $responseId, data: $data) {
    id
    drillDownDetail {
      ...DrillDownDetailParts
    }
  }
}
    ${DrillDownDetailPartsFragmentDoc}`;
export type AdjustThreadResponseDrillDownMutationFn = Apollo.MutationFunction<AdjustThreadResponseDrillDownMutation, AdjustThreadResponseDrillDownMutationVariables>;

/**
 * __useAdjustThreadResponseDrillDownMutation__
 *
 * To run a mutation, you first call `useAdjustThreadResponseDrillDownMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useAdjustThreadResponseDrillDownMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [adjustThreadResponseDrillDownMutation, { data, loading, error }] = useAdjustThreadResponseDrillDownMutation({
 *   variables: {
 *      responseId: // value for 'responseId'
 *      data: // value for 'data'
 *   },
 * });
 */
export function useAdjustThreadResponseDrillDownMutation(baseOptions?: Apollo.MutationHookOptions<AdjustThreadResponseDrillDownMutation, AdjustThreadResponseDrillDownMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<AdjustThreadResponseDrillDownMutation, AdjustThreadResponseDrillDownMutationVariables>(AdjustThreadResponseDrillDownDocument, options);
      }
export type AdjustThreadResponseDrillDownMutationHookResult = ReturnType<typeof useAdjustThreadResponseDrillDownMutation>;
export type AdjustThreadResponseDrillDownMutationResult = Apollo.MutationResult<AdjustThreadResponseDrillDownMutation>;
export type AdjustThreadResponseDrillDownMutationOptions = Apollo.BaseMutationOptions<AdjustThreadResponseDrillDownMutation, AdjustThreadResponseDrillDownMutationVariables>;
export const UpdateThreadResponseDrillDownConfigDocument = gql`
    mutation UpdateThreadResponseDrillDownConfig($responseId: Int!, $pivotConfig: JSON!, $drillStack: JSON) {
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
    ${DrillDownDetailPartsFragmentDoc}`;
export type UpdateThreadResponseDrillDownConfigMutationFn = Apollo.MutationFunction<UpdateThreadResponseDrillDownConfigMutation, UpdateThreadResponseDrillDownConfigMutationVariables>;

/**
 * __useUpdateThreadResponseDrillDownConfigMutation__
 *
 * To run a mutation, you first call `useUpdateThreadResponseDrillDownConfigMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useUpdateThreadResponseDrillDownConfigMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [updateThreadResponseDrillDownConfigMutation, { data, loading, error }] = useUpdateThreadResponseDrillDownConfigMutation({
 *   variables: {
 *      responseId: // value for 'responseId'
 *      pivotConfig: // value for 'pivotConfig'
 *      drillStack: // value for 'drillStack'
 *   },
 * });
 */
export function useUpdateThreadResponseDrillDownConfigMutation(baseOptions?: Apollo.MutationHookOptions<UpdateThreadResponseDrillDownConfigMutation, UpdateThreadResponseDrillDownConfigMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<UpdateThreadResponseDrillDownConfigMutation, UpdateThreadResponseDrillDownConfigMutationVariables>(UpdateThreadResponseDrillDownConfigDocument, options);
      }
export type UpdateThreadResponseDrillDownConfigMutationHookResult = ReturnType<typeof useUpdateThreadResponseDrillDownConfigMutation>;
export type UpdateThreadResponseDrillDownConfigMutationResult = Apollo.MutationResult<UpdateThreadResponseDrillDownConfigMutation>;
export type UpdateThreadResponseDrillDownConfigMutationOptions = Apollo.BaseMutationOptions<UpdateThreadResponseDrillDownConfigMutation, UpdateThreadResponseDrillDownConfigMutationVariables>;
export const RestoreThreadResponseDrillDownDocument = gql`
    mutation RestoreThreadResponseDrillDown($responseId: Int!, $pivotConfig: JSON!, $drillStack: JSON) {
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
    ${DrillDownDetailPartsFragmentDoc}`;
export type RestoreThreadResponseDrillDownMutationFn = Apollo.MutationFunction<RestoreThreadResponseDrillDownMutation, RestoreThreadResponseDrillDownMutationVariables>;

/**
 * __useRestoreThreadResponseDrillDownMutation__
 *
 * To run a mutation, you first call `useRestoreThreadResponseDrillDownMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useRestoreThreadResponseDrillDownMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [restoreThreadResponseDrillDownMutation, { data, loading, error }] = useRestoreThreadResponseDrillDownMutation({
 *   variables: {
 *      responseId: // value for 'responseId'
 *      pivotConfig: // value for 'pivotConfig'
 *      drillStack: // value for 'drillStack'
 *   },
 * });
 */
export function useRestoreThreadResponseDrillDownMutation(baseOptions?: Apollo.MutationHookOptions<RestoreThreadResponseDrillDownMutation, RestoreThreadResponseDrillDownMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<RestoreThreadResponseDrillDownMutation, RestoreThreadResponseDrillDownMutationVariables>(RestoreThreadResponseDrillDownDocument, options);
      }
export type RestoreThreadResponseDrillDownMutationHookResult = ReturnType<typeof useRestoreThreadResponseDrillDownMutation>;
export type RestoreThreadResponseDrillDownMutationResult = Apollo.MutationResult<RestoreThreadResponseDrillDownMutation>;
export type RestoreThreadResponseDrillDownMutationOptions = Apollo.BaseMutationOptions<RestoreThreadResponseDrillDownMutation, RestoreThreadResponseDrillDownMutationVariables>;
export const SavedDrillDownsDocument = gql`
    query SavedDrillDowns {
  savedDrillDowns {
    ...CommonSavedDrillDown
  }
}
    ${CommonSavedDrillDownFragmentDoc}`;

/**
 * __useSavedDrillDownsQuery__
 *
 * To run a query within a React component, call `useSavedDrillDownsQuery` and pass it any options that fit your needs.
 * When your component renders, `useSavedDrillDownsQuery` returns an object from Apollo Client that contains loading, error, and data properties
 * you can use to render your UI.
 *
 * @param baseOptions options that will be passed into the query, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options;
 *
 * @example
 * const { data, loading, error } = useSavedDrillDownsQuery({
 *   variables: {
 *   },
 * });
 */
export function useSavedDrillDownsQuery(baseOptions?: Apollo.QueryHookOptions<SavedDrillDownsQuery, SavedDrillDownsQueryVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useQuery<SavedDrillDownsQuery, SavedDrillDownsQueryVariables>(SavedDrillDownsDocument, options);
      }
export function useSavedDrillDownsLazyQuery(baseOptions?: Apollo.LazyQueryHookOptions<SavedDrillDownsQuery, SavedDrillDownsQueryVariables>) {
          const options = {...defaultOptions, ...baseOptions}
          return Apollo.useLazyQuery<SavedDrillDownsQuery, SavedDrillDownsQueryVariables>(SavedDrillDownsDocument, options);
        }
export type SavedDrillDownsQueryHookResult = ReturnType<typeof useSavedDrillDownsQuery>;
export type SavedDrillDownsLazyQueryHookResult = ReturnType<typeof useSavedDrillDownsLazyQuery>;
export type SavedDrillDownsQueryResult = Apollo.QueryResult<SavedDrillDownsQuery, SavedDrillDownsQueryVariables>;
export const SavedDrillDownDocument = gql`
    query SavedDrillDown($where: SavedDrillDownWhereInput!) {
  savedDrillDown(where: $where) {
    ...CommonSavedDrillDown
  }
}
    ${CommonSavedDrillDownFragmentDoc}`;

/**
 * __useSavedDrillDownQuery__
 *
 * To run a query within a React component, call `useSavedDrillDownQuery` and pass it any options that fit your needs.
 * When your component renders, `useSavedDrillDownQuery` returns an object from Apollo Client that contains loading, error, and data properties
 * you can use to render your UI.
 *
 * @param baseOptions options that will be passed into the query, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options;
 *
 * @example
 * const { data, loading, error } = useSavedDrillDownQuery({
 *   variables: {
 *      where: // value for 'where'
 *   },
 * });
 */
export function useSavedDrillDownQuery(baseOptions: Apollo.QueryHookOptions<SavedDrillDownQuery, SavedDrillDownQueryVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useQuery<SavedDrillDownQuery, SavedDrillDownQueryVariables>(SavedDrillDownDocument, options);
      }
export function useSavedDrillDownLazyQuery(baseOptions?: Apollo.LazyQueryHookOptions<SavedDrillDownQuery, SavedDrillDownQueryVariables>) {
          const options = {...defaultOptions, ...baseOptions}
          return Apollo.useLazyQuery<SavedDrillDownQuery, SavedDrillDownQueryVariables>(SavedDrillDownDocument, options);
        }
export type SavedDrillDownQueryHookResult = ReturnType<typeof useSavedDrillDownQuery>;
export type SavedDrillDownLazyQueryHookResult = ReturnType<typeof useSavedDrillDownLazyQuery>;
export type SavedDrillDownQueryResult = Apollo.QueryResult<SavedDrillDownQuery, SavedDrillDownQueryVariables>;
export const CreateSavedDrillDownDocument = gql`
    mutation CreateSavedDrillDown($data: CreateSavedDrillDownInput!) {
  createSavedDrillDown(data: $data) {
    ...CommonSavedDrillDown
  }
}
    ${CommonSavedDrillDownFragmentDoc}`;
export type CreateSavedDrillDownMutationFn = Apollo.MutationFunction<CreateSavedDrillDownMutation, CreateSavedDrillDownMutationVariables>;

/**
 * __useCreateSavedDrillDownMutation__
 *
 * To run a mutation, you first call `useCreateSavedDrillDownMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useCreateSavedDrillDownMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [createSavedDrillDownMutation, { data, loading, error }] = useCreateSavedDrillDownMutation({
 *   variables: {
 *      data: // value for 'data'
 *   },
 * });
 */
export function useCreateSavedDrillDownMutation(baseOptions?: Apollo.MutationHookOptions<CreateSavedDrillDownMutation, CreateSavedDrillDownMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<CreateSavedDrillDownMutation, CreateSavedDrillDownMutationVariables>(CreateSavedDrillDownDocument, options);
      }
export type CreateSavedDrillDownMutationHookResult = ReturnType<typeof useCreateSavedDrillDownMutation>;
export type CreateSavedDrillDownMutationResult = Apollo.MutationResult<CreateSavedDrillDownMutation>;
export type CreateSavedDrillDownMutationOptions = Apollo.BaseMutationOptions<CreateSavedDrillDownMutation, CreateSavedDrillDownMutationVariables>;
export const UpdateSavedDrillDownDocument = gql`
    mutation UpdateSavedDrillDown($where: SavedDrillDownWhereInput!, $data: UpdateSavedDrillDownInput!) {
  updateSavedDrillDown(where: $where, data: $data) {
    ...CommonSavedDrillDown
  }
}
    ${CommonSavedDrillDownFragmentDoc}`;
export type UpdateSavedDrillDownMutationFn = Apollo.MutationFunction<UpdateSavedDrillDownMutation, UpdateSavedDrillDownMutationVariables>;

/**
 * __useUpdateSavedDrillDownMutation__
 *
 * To run a mutation, you first call `useUpdateSavedDrillDownMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useUpdateSavedDrillDownMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [updateSavedDrillDownMutation, { data, loading, error }] = useUpdateSavedDrillDownMutation({
 *   variables: {
 *      where: // value for 'where'
 *      data: // value for 'data'
 *   },
 * });
 */
export function useUpdateSavedDrillDownMutation(baseOptions?: Apollo.MutationHookOptions<UpdateSavedDrillDownMutation, UpdateSavedDrillDownMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<UpdateSavedDrillDownMutation, UpdateSavedDrillDownMutationVariables>(UpdateSavedDrillDownDocument, options);
      }
export type UpdateSavedDrillDownMutationHookResult = ReturnType<typeof useUpdateSavedDrillDownMutation>;
export type UpdateSavedDrillDownMutationResult = Apollo.MutationResult<UpdateSavedDrillDownMutation>;
export type UpdateSavedDrillDownMutationOptions = Apollo.BaseMutationOptions<UpdateSavedDrillDownMutation, UpdateSavedDrillDownMutationVariables>;
export const DeleteSavedDrillDownDocument = gql`
    mutation DeleteSavedDrillDown($where: SavedDrillDownWhereInput!) {
  deleteSavedDrillDown(where: $where)
}
    `;
export type DeleteSavedDrillDownMutationFn = Apollo.MutationFunction<DeleteSavedDrillDownMutation, DeleteSavedDrillDownMutationVariables>;

/**
 * __useDeleteSavedDrillDownMutation__
 *
 * To run a mutation, you first call `useDeleteSavedDrillDownMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useDeleteSavedDrillDownMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [deleteSavedDrillDownMutation, { data, loading, error }] = useDeleteSavedDrillDownMutation({
 *   variables: {
 *      where: // value for 'where'
 *   },
 * });
 */
export function useDeleteSavedDrillDownMutation(baseOptions?: Apollo.MutationHookOptions<DeleteSavedDrillDownMutation, DeleteSavedDrillDownMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<DeleteSavedDrillDownMutation, DeleteSavedDrillDownMutationVariables>(DeleteSavedDrillDownDocument, options);
      }
export type DeleteSavedDrillDownMutationHookResult = ReturnType<typeof useDeleteSavedDrillDownMutation>;
export type DeleteSavedDrillDownMutationResult = Apollo.MutationResult<DeleteSavedDrillDownMutation>;
export type DeleteSavedDrillDownMutationOptions = Apollo.BaseMutationOptions<DeleteSavedDrillDownMutation, DeleteSavedDrillDownMutationVariables>;