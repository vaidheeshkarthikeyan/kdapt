import { gql } from '@apollo/client';

export const COMMON_SAVED_FULL_REPORT = gql`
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

export const SAVED_FULL_REPORTS = gql`
  query SavedFullReports {
    savedFullReports {
      ...CommonSavedFullReport
    }
  }
  ${COMMON_SAVED_FULL_REPORT}
`;

export const SAVED_FULL_REPORT = gql`
  query SavedFullReport($where: SavedFullReportWhereInput!) {
    savedFullReport(where: $where) {
      ...CommonSavedFullReport
    }
  }
  ${COMMON_SAVED_FULL_REPORT}
`;

export const CREATE_SAVED_FULL_REPORT = gql`
  mutation CreateSavedFullReport($data: CreateSavedFullReportInput!) {
    createSavedFullReport(data: $data) {
      ...CommonSavedFullReport
    }
  }
  ${COMMON_SAVED_FULL_REPORT}
`;

export const UPDATE_SAVED_FULL_REPORT = gql`
  mutation UpdateSavedFullReport(
    $where: SavedFullReportWhereInput!
    $data: UpdateSavedFullReportInput!
  ) {
    updateSavedFullReport(where: $where, data: $data) {
      ...CommonSavedFullReport
    }
  }
  ${COMMON_SAVED_FULL_REPORT}
`;

export const DELETE_SAVED_FULL_REPORT = gql`
  mutation DeleteSavedFullReport($where: SavedFullReportWhereInput!) {
    deleteSavedFullReport(where: $where)
  }
`;
