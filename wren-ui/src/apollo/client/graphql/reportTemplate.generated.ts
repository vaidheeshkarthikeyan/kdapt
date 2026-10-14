import * as Types from './__types__';

import { gql } from '@apollo/client';
import * as Apollo from '@apollo/client';
const defaultOptions = {} as const;
export type CommonReportTemplateFragment = { __typename?: 'ReportTemplate', id: number, projectId: number, name: string, isBuiltIn: boolean, config: any, createdAt?: string | null, updatedAt?: string | null };

export type ReportTemplatesQueryVariables = Types.Exact<{ [key: string]: never; }>;


export type ReportTemplatesQuery = { __typename?: 'Query', reportTemplates: Array<{ __typename?: 'ReportTemplate', id: number, projectId: number, name: string, isBuiltIn: boolean, config: any, createdAt?: string | null, updatedAt?: string | null }> };

export type ReportTemplateQueryVariables = Types.Exact<{
  where: Types.ReportTemplateWhereInput;
}>;


export type ReportTemplateQuery = { __typename?: 'Query', reportTemplate: { __typename?: 'ReportTemplate', id: number, projectId: number, name: string, isBuiltIn: boolean, config: any, createdAt?: string | null, updatedAt?: string | null } };

export type CreateReportTemplateMutationVariables = Types.Exact<{
  data: Types.CreateReportTemplateInput;
}>;


export type CreateReportTemplateMutation = { __typename?: 'Mutation', createReportTemplate: { __typename?: 'ReportTemplate', id: number, projectId: number, name: string, isBuiltIn: boolean, config: any, createdAt?: string | null, updatedAt?: string | null } };

export type UpdateReportTemplateMutationVariables = Types.Exact<{
  where: Types.ReportTemplateWhereInput;
  data: Types.UpdateReportTemplateInput;
}>;


export type UpdateReportTemplateMutation = { __typename?: 'Mutation', updateReportTemplate: { __typename?: 'ReportTemplate', id: number, projectId: number, name: string, isBuiltIn: boolean, config: any, createdAt?: string | null, updatedAt?: string | null } };

export type DeleteReportTemplateMutationVariables = Types.Exact<{
  where: Types.ReportTemplateWhereInput;
}>;


export type DeleteReportTemplateMutation = { __typename?: 'Mutation', deleteReportTemplate: boolean };

export type DuplicateReportTemplateMutationVariables = Types.Exact<{
  where: Types.ReportTemplateWhereInput;
}>;


export type DuplicateReportTemplateMutation = { __typename?: 'Mutation', duplicateReportTemplate: { __typename?: 'ReportTemplate', id: number, projectId: number, name: string, isBuiltIn: boolean, config: any, createdAt?: string | null, updatedAt?: string | null } };

export const CommonReportTemplateFragmentDoc = gql`
    fragment CommonReportTemplate on ReportTemplate {
  id
  projectId
  name
  isBuiltIn
  config
  createdAt
  updatedAt
}
    `;
export const ReportTemplatesDocument = gql`
    query ReportTemplates {
  reportTemplates {
    ...CommonReportTemplate
  }
}
    ${CommonReportTemplateFragmentDoc}`;

/**
 * __useReportTemplatesQuery__
 *
 * To run a query within a React component, call `useReportTemplatesQuery` and pass it any options that fit your needs.
 * When your component renders, `useReportTemplatesQuery` returns an object from Apollo Client that contains loading, error, and data properties
 * you can use to render your UI.
 *
 * @param baseOptions options that will be passed into the query, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options;
 *
 * @example
 * const { data, loading, error } = useReportTemplatesQuery({
 *   variables: {
 *   },
 * });
 */
export function useReportTemplatesQuery(baseOptions?: Apollo.QueryHookOptions<ReportTemplatesQuery, ReportTemplatesQueryVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useQuery<ReportTemplatesQuery, ReportTemplatesQueryVariables>(ReportTemplatesDocument, options);
      }
export function useReportTemplatesLazyQuery(baseOptions?: Apollo.LazyQueryHookOptions<ReportTemplatesQuery, ReportTemplatesQueryVariables>) {
          const options = {...defaultOptions, ...baseOptions}
          return Apollo.useLazyQuery<ReportTemplatesQuery, ReportTemplatesQueryVariables>(ReportTemplatesDocument, options);
        }
export type ReportTemplatesQueryHookResult = ReturnType<typeof useReportTemplatesQuery>;
export type ReportTemplatesLazyQueryHookResult = ReturnType<typeof useReportTemplatesLazyQuery>;
export type ReportTemplatesQueryResult = Apollo.QueryResult<ReportTemplatesQuery, ReportTemplatesQueryVariables>;
export const ReportTemplateDocument = gql`
    query ReportTemplate($where: ReportTemplateWhereInput!) {
  reportTemplate(where: $where) {
    ...CommonReportTemplate
  }
}
    ${CommonReportTemplateFragmentDoc}`;

/**
 * __useReportTemplateQuery__
 *
 * To run a query within a React component, call `useReportTemplateQuery` and pass it any options that fit your needs.
 * When your component renders, `useReportTemplateQuery` returns an object from Apollo Client that contains loading, error, and data properties
 * you can use to render your UI.
 *
 * @param baseOptions options that will be passed into the query, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options;
 *
 * @example
 * const { data, loading, error } = useReportTemplateQuery({
 *   variables: {
 *      where: // value for 'where'
 *   },
 * });
 */
export function useReportTemplateQuery(baseOptions: Apollo.QueryHookOptions<ReportTemplateQuery, ReportTemplateQueryVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useQuery<ReportTemplateQuery, ReportTemplateQueryVariables>(ReportTemplateDocument, options);
      }
export function useReportTemplateLazyQuery(baseOptions?: Apollo.LazyQueryHookOptions<ReportTemplateQuery, ReportTemplateQueryVariables>) {
          const options = {...defaultOptions, ...baseOptions}
          return Apollo.useLazyQuery<ReportTemplateQuery, ReportTemplateQueryVariables>(ReportTemplateDocument, options);
        }
export type ReportTemplateQueryHookResult = ReturnType<typeof useReportTemplateQuery>;
export type ReportTemplateLazyQueryHookResult = ReturnType<typeof useReportTemplateLazyQuery>;
export type ReportTemplateQueryResult = Apollo.QueryResult<ReportTemplateQuery, ReportTemplateQueryVariables>;
export const CreateReportTemplateDocument = gql`
    mutation CreateReportTemplate($data: CreateReportTemplateInput!) {
  createReportTemplate(data: $data) {
    ...CommonReportTemplate
  }
}
    ${CommonReportTemplateFragmentDoc}`;
export type CreateReportTemplateMutationFn = Apollo.MutationFunction<CreateReportTemplateMutation, CreateReportTemplateMutationVariables>;

/**
 * __useCreateReportTemplateMutation__
 *
 * To run a mutation, you first call `useCreateReportTemplateMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useCreateReportTemplateMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [createReportTemplateMutation, { data, loading, error }] = useCreateReportTemplateMutation({
 *   variables: {
 *      data: // value for 'data'
 *   },
 * });
 */
export function useCreateReportTemplateMutation(baseOptions?: Apollo.MutationHookOptions<CreateReportTemplateMutation, CreateReportTemplateMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<CreateReportTemplateMutation, CreateReportTemplateMutationVariables>(CreateReportTemplateDocument, options);
      }
export type CreateReportTemplateMutationHookResult = ReturnType<typeof useCreateReportTemplateMutation>;
export type CreateReportTemplateMutationResult = Apollo.MutationResult<CreateReportTemplateMutation>;
export type CreateReportTemplateMutationOptions = Apollo.BaseMutationOptions<CreateReportTemplateMutation, CreateReportTemplateMutationVariables>;
export const UpdateReportTemplateDocument = gql`
    mutation UpdateReportTemplate($where: ReportTemplateWhereInput!, $data: UpdateReportTemplateInput!) {
  updateReportTemplate(where: $where, data: $data) {
    ...CommonReportTemplate
  }
}
    ${CommonReportTemplateFragmentDoc}`;
export type UpdateReportTemplateMutationFn = Apollo.MutationFunction<UpdateReportTemplateMutation, UpdateReportTemplateMutationVariables>;

/**
 * __useUpdateReportTemplateMutation__
 *
 * To run a mutation, you first call `useUpdateReportTemplateMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useUpdateReportTemplateMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [updateReportTemplateMutation, { data, loading, error }] = useUpdateReportTemplateMutation({
 *   variables: {
 *      where: // value for 'where'
 *      data: // value for 'data'
 *   },
 * });
 */
export function useUpdateReportTemplateMutation(baseOptions?: Apollo.MutationHookOptions<UpdateReportTemplateMutation, UpdateReportTemplateMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<UpdateReportTemplateMutation, UpdateReportTemplateMutationVariables>(UpdateReportTemplateDocument, options);
      }
export type UpdateReportTemplateMutationHookResult = ReturnType<typeof useUpdateReportTemplateMutation>;
export type UpdateReportTemplateMutationResult = Apollo.MutationResult<UpdateReportTemplateMutation>;
export type UpdateReportTemplateMutationOptions = Apollo.BaseMutationOptions<UpdateReportTemplateMutation, UpdateReportTemplateMutationVariables>;
export const DeleteReportTemplateDocument = gql`
    mutation DeleteReportTemplate($where: ReportTemplateWhereInput!) {
  deleteReportTemplate(where: $where)
}
    `;
export type DeleteReportTemplateMutationFn = Apollo.MutationFunction<DeleteReportTemplateMutation, DeleteReportTemplateMutationVariables>;

/**
 * __useDeleteReportTemplateMutation__
 *
 * To run a mutation, you first call `useDeleteReportTemplateMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useDeleteReportTemplateMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [deleteReportTemplateMutation, { data, loading, error }] = useDeleteReportTemplateMutation({
 *   variables: {
 *      where: // value for 'where'
 *   },
 * });
 */
export function useDeleteReportTemplateMutation(baseOptions?: Apollo.MutationHookOptions<DeleteReportTemplateMutation, DeleteReportTemplateMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<DeleteReportTemplateMutation, DeleteReportTemplateMutationVariables>(DeleteReportTemplateDocument, options);
      }
export type DeleteReportTemplateMutationHookResult = ReturnType<typeof useDeleteReportTemplateMutation>;
export type DeleteReportTemplateMutationResult = Apollo.MutationResult<DeleteReportTemplateMutation>;
export type DeleteReportTemplateMutationOptions = Apollo.BaseMutationOptions<DeleteReportTemplateMutation, DeleteReportTemplateMutationVariables>;
export const DuplicateReportTemplateDocument = gql`
    mutation DuplicateReportTemplate($where: ReportTemplateWhereInput!) {
  duplicateReportTemplate(where: $where) {
    ...CommonReportTemplate
  }
}
    ${CommonReportTemplateFragmentDoc}`;
export type DuplicateReportTemplateMutationFn = Apollo.MutationFunction<DuplicateReportTemplateMutation, DuplicateReportTemplateMutationVariables>;

/**
 * __useDuplicateReportTemplateMutation__
 *
 * To run a mutation, you first call `useDuplicateReportTemplateMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useDuplicateReportTemplateMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [duplicateReportTemplateMutation, { data, loading, error }] = useDuplicateReportTemplateMutation({
 *   variables: {
 *      where: // value for 'where'
 *   },
 * });
 */
export function useDuplicateReportTemplateMutation(baseOptions?: Apollo.MutationHookOptions<DuplicateReportTemplateMutation, DuplicateReportTemplateMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<DuplicateReportTemplateMutation, DuplicateReportTemplateMutationVariables>(DuplicateReportTemplateDocument, options);
      }
export type DuplicateReportTemplateMutationHookResult = ReturnType<typeof useDuplicateReportTemplateMutation>;
export type DuplicateReportTemplateMutationResult = Apollo.MutationResult<DuplicateReportTemplateMutation>;
export type DuplicateReportTemplateMutationOptions = Apollo.BaseMutationOptions<DuplicateReportTemplateMutation, DuplicateReportTemplateMutationVariables>;