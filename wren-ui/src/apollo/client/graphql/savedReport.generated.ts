import * as Types from './__types__';

import { gql } from '@apollo/client';
import { CommonReportTemplateFragmentDoc } from './reportTemplate.generated';
import * as Apollo from '@apollo/client';
const defaultOptions = {} as const;
export type CommonSavedReportFragment = { __typename?: 'SavedReport', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, templateId: number, createdAt: string, updatedAt: string, template?: { __typename?: 'ReportTemplate', id: number, projectId: number, name: string, isBuiltIn: boolean, config: any, createdAt?: string | null, updatedAt?: string | null } | null };

export type SavedReportsQueryVariables = Types.Exact<{ [key: string]: never; }>;


export type SavedReportsQuery = { __typename?: 'Query', savedReports: Array<{ __typename?: 'SavedReport', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, templateId: number, createdAt: string, updatedAt: string, template?: { __typename?: 'ReportTemplate', id: number, projectId: number, name: string, isBuiltIn: boolean, config: any, createdAt?: string | null, updatedAt?: string | null } | null }> };

export type SavedReportQueryVariables = Types.Exact<{
  where: Types.SavedReportWhereInput;
}>;


export type SavedReportQuery = { __typename?: 'Query', savedReport: { __typename?: 'SavedReport', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, templateId: number, createdAt: string, updatedAt: string, template?: { __typename?: 'ReportTemplate', id: number, projectId: number, name: string, isBuiltIn: boolean, config: any, createdAt?: string | null, updatedAt?: string | null } | null } };

export type CreateSavedReportMutationVariables = Types.Exact<{
  data: Types.CreateSavedReportInput;
}>;


export type CreateSavedReportMutation = { __typename?: 'Mutation', createSavedReport: { __typename?: 'SavedReport', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, templateId: number, createdAt: string, updatedAt: string, template?: { __typename?: 'ReportTemplate', id: number, projectId: number, name: string, isBuiltIn: boolean, config: any, createdAt?: string | null, updatedAt?: string | null } | null } };

export type UpdateSavedReportMutationVariables = Types.Exact<{
  where: Types.SavedReportWhereInput;
  data: Types.UpdateSavedReportInput;
}>;


export type UpdateSavedReportMutation = { __typename?: 'Mutation', updateSavedReport: { __typename?: 'SavedReport', id: number, projectId: number, name: string, description?: string | null, threadResponseId: number, templateId: number, createdAt: string, updatedAt: string, template?: { __typename?: 'ReportTemplate', id: number, projectId: number, name: string, isBuiltIn: boolean, config: any, createdAt?: string | null, updatedAt?: string | null } | null } };

export type DeleteSavedReportMutationVariables = Types.Exact<{
  where: Types.SavedReportWhereInput;
}>;


export type DeleteSavedReportMutation = { __typename?: 'Mutation', deleteSavedReport: boolean };

export const CommonSavedReportFragmentDoc = gql`
    fragment CommonSavedReport on SavedReport {
  id
  projectId
  name
  description
  threadResponseId
  templateId
  template {
    ...CommonReportTemplate
  }
  createdAt
  updatedAt
}
    ${CommonReportTemplateFragmentDoc}`;
export const SavedReportsDocument = gql`
    query SavedReports {
  savedReports {
    ...CommonSavedReport
  }
}
    ${CommonSavedReportFragmentDoc}`;

/**
 * __useSavedReportsQuery__
 *
 * To run a query within a React component, call `useSavedReportsQuery` and pass it any options that fit your needs.
 * When your component renders, `useSavedReportsQuery` returns an object from Apollo Client that contains loading, error, and data properties
 * you can use to render your UI.
 *
 * @param baseOptions options that will be passed into the query, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options;
 *
 * @example
 * const { data, loading, error } = useSavedReportsQuery({
 *   variables: {
 *   },
 * });
 */
export function useSavedReportsQuery(baseOptions?: Apollo.QueryHookOptions<SavedReportsQuery, SavedReportsQueryVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useQuery<SavedReportsQuery, SavedReportsQueryVariables>(SavedReportsDocument, options);
      }
export function useSavedReportsLazyQuery(baseOptions?: Apollo.LazyQueryHookOptions<SavedReportsQuery, SavedReportsQueryVariables>) {
          const options = {...defaultOptions, ...baseOptions}
          return Apollo.useLazyQuery<SavedReportsQuery, SavedReportsQueryVariables>(SavedReportsDocument, options);
        }
export type SavedReportsQueryHookResult = ReturnType<typeof useSavedReportsQuery>;
export type SavedReportsLazyQueryHookResult = ReturnType<typeof useSavedReportsLazyQuery>;
export type SavedReportsQueryResult = Apollo.QueryResult<SavedReportsQuery, SavedReportsQueryVariables>;
export const SavedReportDocument = gql`
    query SavedReport($where: SavedReportWhereInput!) {
  savedReport(where: $where) {
    ...CommonSavedReport
  }
}
    ${CommonSavedReportFragmentDoc}`;

/**
 * __useSavedReportQuery__
 *
 * To run a query within a React component, call `useSavedReportQuery` and pass it any options that fit your needs.
 * When your component renders, `useSavedReportQuery` returns an object from Apollo Client that contains loading, error, and data properties
 * you can use to render your UI.
 *
 * @param baseOptions options that will be passed into the query, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options;
 *
 * @example
 * const { data, loading, error } = useSavedReportQuery({
 *   variables: {
 *      where: // value for 'where'
 *   },
 * });
 */
export function useSavedReportQuery(baseOptions: Apollo.QueryHookOptions<SavedReportQuery, SavedReportQueryVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useQuery<SavedReportQuery, SavedReportQueryVariables>(SavedReportDocument, options);
      }
export function useSavedReportLazyQuery(baseOptions?: Apollo.LazyQueryHookOptions<SavedReportQuery, SavedReportQueryVariables>) {
          const options = {...defaultOptions, ...baseOptions}
          return Apollo.useLazyQuery<SavedReportQuery, SavedReportQueryVariables>(SavedReportDocument, options);
        }
export type SavedReportQueryHookResult = ReturnType<typeof useSavedReportQuery>;
export type SavedReportLazyQueryHookResult = ReturnType<typeof useSavedReportLazyQuery>;
export type SavedReportQueryResult = Apollo.QueryResult<SavedReportQuery, SavedReportQueryVariables>;
export const CreateSavedReportDocument = gql`
    mutation CreateSavedReport($data: CreateSavedReportInput!) {
  createSavedReport(data: $data) {
    ...CommonSavedReport
  }
}
    ${CommonSavedReportFragmentDoc}`;
export type CreateSavedReportMutationFn = Apollo.MutationFunction<CreateSavedReportMutation, CreateSavedReportMutationVariables>;

/**
 * __useCreateSavedReportMutation__
 *
 * To run a mutation, you first call `useCreateSavedReportMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useCreateSavedReportMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [createSavedReportMutation, { data, loading, error }] = useCreateSavedReportMutation({
 *   variables: {
 *      data: // value for 'data'
 *   },
 * });
 */
export function useCreateSavedReportMutation(baseOptions?: Apollo.MutationHookOptions<CreateSavedReportMutation, CreateSavedReportMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<CreateSavedReportMutation, CreateSavedReportMutationVariables>(CreateSavedReportDocument, options);
      }
export type CreateSavedReportMutationHookResult = ReturnType<typeof useCreateSavedReportMutation>;
export type CreateSavedReportMutationResult = Apollo.MutationResult<CreateSavedReportMutation>;
export type CreateSavedReportMutationOptions = Apollo.BaseMutationOptions<CreateSavedReportMutation, CreateSavedReportMutationVariables>;
export const UpdateSavedReportDocument = gql`
    mutation UpdateSavedReport($where: SavedReportWhereInput!, $data: UpdateSavedReportInput!) {
  updateSavedReport(where: $where, data: $data) {
    ...CommonSavedReport
  }
}
    ${CommonSavedReportFragmentDoc}`;
export type UpdateSavedReportMutationFn = Apollo.MutationFunction<UpdateSavedReportMutation, UpdateSavedReportMutationVariables>;

/**
 * __useUpdateSavedReportMutation__
 *
 * To run a mutation, you first call `useUpdateSavedReportMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useUpdateSavedReportMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [updateSavedReportMutation, { data, loading, error }] = useUpdateSavedReportMutation({
 *   variables: {
 *      where: // value for 'where'
 *      data: // value for 'data'
 *   },
 * });
 */
export function useUpdateSavedReportMutation(baseOptions?: Apollo.MutationHookOptions<UpdateSavedReportMutation, UpdateSavedReportMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<UpdateSavedReportMutation, UpdateSavedReportMutationVariables>(UpdateSavedReportDocument, options);
      }
export type UpdateSavedReportMutationHookResult = ReturnType<typeof useUpdateSavedReportMutation>;
export type UpdateSavedReportMutationResult = Apollo.MutationResult<UpdateSavedReportMutation>;
export type UpdateSavedReportMutationOptions = Apollo.BaseMutationOptions<UpdateSavedReportMutation, UpdateSavedReportMutationVariables>;
export const DeleteSavedReportDocument = gql`
    mutation DeleteSavedReport($where: SavedReportWhereInput!) {
  deleteSavedReport(where: $where)
}
    `;
export type DeleteSavedReportMutationFn = Apollo.MutationFunction<DeleteSavedReportMutation, DeleteSavedReportMutationVariables>;

/**
 * __useDeleteSavedReportMutation__
 *
 * To run a mutation, you first call `useDeleteSavedReportMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useDeleteSavedReportMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [deleteSavedReportMutation, { data, loading, error }] = useDeleteSavedReportMutation({
 *   variables: {
 *      where: // value for 'where'
 *   },
 * });
 */
export function useDeleteSavedReportMutation(baseOptions?: Apollo.MutationHookOptions<DeleteSavedReportMutation, DeleteSavedReportMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<DeleteSavedReportMutation, DeleteSavedReportMutationVariables>(DeleteSavedReportDocument, options);
      }
export type DeleteSavedReportMutationHookResult = ReturnType<typeof useDeleteSavedReportMutation>;
export type DeleteSavedReportMutationResult = Apollo.MutationResult<DeleteSavedReportMutation>;
export type DeleteSavedReportMutationOptions = Apollo.BaseMutationOptions<DeleteSavedReportMutation, DeleteSavedReportMutationVariables>;