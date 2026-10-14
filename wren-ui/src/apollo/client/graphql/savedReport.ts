import { gql } from '@apollo/client';
import { COMMON_REPORT_TEMPLATE } from './reportTemplate';

export const COMMON_SAVED_REPORT = gql`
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
  ${COMMON_REPORT_TEMPLATE}
`;

export const SAVED_REPORTS = gql`
  query SavedReports {
    savedReports {
      ...CommonSavedReport
    }
  }
  ${COMMON_SAVED_REPORT}
`;

export const SAVED_REPORT = gql`
  query SavedReport($where: SavedReportWhereInput!) {
    savedReport(where: $where) {
      ...CommonSavedReport
    }
  }
  ${COMMON_SAVED_REPORT}
`;

export const CREATE_SAVED_REPORT = gql`
  mutation CreateSavedReport($data: CreateSavedReportInput!) {
    createSavedReport(data: $data) {
      ...CommonSavedReport
    }
  }
  ${COMMON_SAVED_REPORT}
`;

export const UPDATE_SAVED_REPORT = gql`
  mutation UpdateSavedReport(
    $where: SavedReportWhereInput!
    $data: UpdateSavedReportInput!
  ) {
    updateSavedReport(where: $where, data: $data) {
      ...CommonSavedReport
    }
  }
  ${COMMON_SAVED_REPORT}
`;

export const DELETE_SAVED_REPORT = gql`
  mutation DeleteSavedReport($where: SavedReportWhereInput!) {
    deleteSavedReport(where: $where)
  }
`;
