import * as Types from './__types__';

import { gql } from '@apollo/client';
import * as Apollo from '@apollo/client';
const defaultOptions = {} as const;
export type CommonSavedFullReportFragment = { __typename?: 'SavedFullReport', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, groupByConfig?: any | null, rowsPerPage?: number | null, createdAt: string, updatedAt: string };

export type SavedFullReportsQueryVariables = Types.Exact<{ [key: string]: never; }>;


export type SavedFullReportsQuery = { __typename?: 'Query', savedFullReports: Array<{ __typename?: 'SavedFullReport', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, groupByConfig?: any | null, rowsPerPage?: number | null, createdAt: string, updatedAt: string }> };

export type SavedFullReportQueryVariables = Types.Exact<{
  where: Types.SavedFullReportWhereInput;
}>;


export type SavedFullReportQuery = { __typename?: 'Query', savedFullReport: { __typename?: 'SavedFullReport', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, groupByConfig?: any | null, rowsPerPage?: number | null, createdAt: string, updatedAt: string } };

export type CreateSavedFullReportMutationVariables = Types.Exact<{
  data: Types.CreateSavedFullReportInput;
}>;


export type CreateSavedFullReportMutation = { __typename?: 'Mutation', createSavedFullReport: { __typename?: 'SavedFullReport', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, groupByConfig?: any | null, rowsPerPage?: number | null, createdAt: string, updatedAt: string } };

export type UpdateSavedFullReportMutationVariables = Types.Exact<{
  where: Types.SavedFullReportWhereInput;
  data: Types.UpdateSavedFullReportInput;
}>;


export type UpdateSavedFullReportMutation = { __typename?: 'Mutation', updateSavedFullReport: { __typename?: 'SavedFullReport', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, groupByConfig?: any | null, rowsPerPage?: number | null, createdAt: string, updatedAt: string } };

export type DeleteSavedFullReportMutationVariables = Types.Exact<{
  where: Types.SavedFullReportWhereInput;
}>;


export type DeleteSavedFullReportMutation = { __typename?: 'Mutation', deleteSavedFullReport: boolean };

export const CommonSavedFullReportFragmentDoc = gql`
    fragment CommonSavedFullReport on SavedFullReport {
  id
  projectId
  name
  description
  threadResponseId
  groupByConfig
  rowsPerPage
  createdAt
  updatedAt
}
    `;
export const SavedFullReportsDocument = gql`
    query SavedFullReports {
  savedFullReports {
    ...CommonSavedFullReport
  }
}
    ${CommonSavedFullReportFragmentDoc}`;

/**
 * __useSavedFullReportsQuery__
 *
 * To run a query within a React component, call `useSavedFullReportsQuery` and pass it any options that fit your needs.
 * When your component renders, `useSavedFullReportsQuery` returns an object from Apollo Client that contains loading, error, and data properties
 * you can use to render your UI.
 *
 * @param baseOptions options that will be passed into the query, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options;
 *
 * @example
 * const { data, loading, error } = useSavedFullReportsQuery({
 *   variables: {
 *   },
 * });
 */
export function useSavedFullReportsQuery(baseOptions?: Apollo.QueryHookOptions<SavedFullReportsQuery, SavedFullReportsQueryVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useQuery<SavedFullReportsQuery, SavedFullReportsQueryVariables>(SavedFullReportsDocument, options);
      }
export function useSavedFullReportsLazyQuery(baseOptions?: Apollo.LazyQueryHookOptions<SavedFullReportsQuery, SavedFullReportsQueryVariables>) {
          const options = {...defaultOptions, ...baseOptions}
          return Apollo.useLazyQuery<SavedFullReportsQuery, SavedFullReportsQueryVariables>(SavedFullReportsDocument, options);
        }
export type SavedFullReportsQueryHookResult = ReturnType<typeof useSavedFullReportsQuery>;
export type SavedFullReportsLazyQueryHookResult = ReturnType<typeof useSavedFullReportsLazyQuery>;
export type SavedFullReportsQueryResult = Apollo.QueryResult<SavedFullReportsQuery, SavedFullReportsQueryVariables>;
export const SavedFullReportDocument = gql`
    query SavedFullReport($where: SavedFullReportWhereInput!) {
  savedFullReport(where: $where) {
    ...CommonSavedFullReport
  }
}
    ${CommonSavedFullReportFragmentDoc}`;

/**
 * __useSavedFullReportQuery__
 *
 * To run a query within a React component, call `useSavedFullReportQuery` and pass it any options that fit your needs.
 * When your component renders, `useSavedFullReportQuery` returns an object from Apollo Client that contains loading, error, and data properties
 * you can use to render your UI.
 *
 * @param baseOptions options that will be passed into the query, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options;
 *
 * @example
 * const { data, loading, error } = useSavedFullReportQuery({
 *   variables: {
 *      where: // value for 'where'
 *   },
 * });
 */
export function useSavedFullReportQuery(baseOptions: Apollo.QueryHookOptions<SavedFullReportQuery, SavedFullReportQueryVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useQuery<SavedFullReportQuery, SavedFullReportQueryVariables>(SavedFullReportDocument, options);
      }
export function useSavedFullReportLazyQuery(baseOptions?: Apollo.LazyQueryHookOptions<SavedFullReportQuery, SavedFullReportQueryVariables>) {
          const options = {...defaultOptions, ...baseOptions}
          return Apollo.useLazyQuery<SavedFullReportQuery, SavedFullReportQueryVariables>(SavedFullReportDocument, options);
        }
export type SavedFullReportQueryHookResult = ReturnType<typeof useSavedFullReportQuery>;
export type SavedFullReportLazyQueryHookResult = ReturnType<typeof useSavedFullReportLazyQuery>;
export type SavedFullReportQueryResult = Apollo.QueryResult<SavedFullReportQuery, SavedFullReportQueryVariables>;
export const CreateSavedFullReportDocument = gql`
    mutation CreateSavedFullReport($data: CreateSavedFullReportInput!) {
  createSavedFullReport(data: $data) {
    ...CommonSavedFullReport
  }
}
    ${CommonSavedFullReportFragmentDoc}`;
export type CreateSavedFullReportMutationFn = Apollo.MutationFunction<CreateSavedFullReportMutation, CreateSavedFullReportMutationVariables>;

/**
 * __useCreateSavedFullReportMutation__
 *
 * To run a mutation, you first call `useCreateSavedFullReportMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useCreateSavedFullReportMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [createSavedFullReportMutation, { data, loading, error }] = useCreateSavedFullReportMutation({
 *   variables: {
 *      data: // value for 'data'
 *   },
 * });
 */
export function useCreateSavedFullReportMutation(baseOptions?: Apollo.MutationHookOptions<CreateSavedFullReportMutation, CreateSavedFullReportMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<CreateSavedFullReportMutation, CreateSavedFullReportMutationVariables>(CreateSavedFullReportDocument, options);
      }
export type CreateSavedFullReportMutationHookResult = ReturnType<typeof useCreateSavedFullReportMutation>;
export type CreateSavedFullReportMutationResult = Apollo.MutationResult<CreateSavedFullReportMutation>;
export type CreateSavedFullReportMutationOptions = Apollo.BaseMutationOptions<CreateSavedFullReportMutation, CreateSavedFullReportMutationVariables>;
export const UpdateSavedFullReportDocument = gql`
    mutation UpdateSavedFullReport($where: SavedFullReportWhereInput!, $data: UpdateSavedFullReportInput!) {
  updateSavedFullReport(where: $where, data: $data) {
    ...CommonSavedFullReport
  }
}
    ${CommonSavedFullReportFragmentDoc}`;
export type UpdateSavedFullReportMutationFn = Apollo.MutationFunction<UpdateSavedFullReportMutation, UpdateSavedFullReportMutationVariables>;

/**
 * __useUpdateSavedFullReportMutation__
 *
 * To run a mutation, you first call `useUpdateSavedFullReportMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useUpdateSavedFullReportMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [updateSavedFullReportMutation, { data, loading, error }] = useUpdateSavedFullReportMutation({
 *   variables: {
 *      where: // value for 'where'
 *      data: // value for 'data'
 *   },
 * });
 */
export function useUpdateSavedFullReportMutation(baseOptions?: Apollo.MutationHookOptions<UpdateSavedFullReportMutation, UpdateSavedFullReportMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<UpdateSavedFullReportMutation, UpdateSavedFullReportMutationVariables>(UpdateSavedFullReportDocument, options);
      }
export type UpdateSavedFullReportMutationHookResult = ReturnType<typeof useUpdateSavedFullReportMutation>;
export type UpdateSavedFullReportMutationResult = Apollo.MutationResult<UpdateSavedFullReportMutation>;
export type UpdateSavedFullReportMutationOptions = Apollo.BaseMutationOptions<UpdateSavedFullReportMutation, UpdateSavedFullReportMutationVariables>;
export const DeleteSavedFullReportDocument = gql`
    mutation DeleteSavedFullReport($where: SavedFullReportWhereInput!) {
  deleteSavedFullReport(where: $where)
}
    `;
export type DeleteSavedFullReportMutationFn = Apollo.MutationFunction<DeleteSavedFullReportMutation, DeleteSavedFullReportMutationVariables>;

/**
 * __useDeleteSavedFullReportMutation__
 *
 * To run a mutation, you first call `useDeleteSavedFullReportMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useDeleteSavedFullReportMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [deleteSavedFullReportMutation, { data, loading, error }] = useDeleteSavedFullReportMutation({
 *   variables: {
 *      where: // value for 'where'
 *   },
 * });
 */
export function useDeleteSavedFullReportMutation(baseOptions?: Apollo.MutationHookOptions<DeleteSavedFullReportMutation, DeleteSavedFullReportMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<DeleteSavedFullReportMutation, DeleteSavedFullReportMutationVariables>(DeleteSavedFullReportDocument, options);
      }
export type DeleteSavedFullReportMutationHookResult = ReturnType<typeof useDeleteSavedFullReportMutation>;
export type DeleteSavedFullReportMutationResult = Apollo.MutationResult<DeleteSavedFullReportMutation>;
export type DeleteSavedFullReportMutationOptions = Apollo.BaseMutationOptions<DeleteSavedFullReportMutation, DeleteSavedFullReportMutationVariables>;