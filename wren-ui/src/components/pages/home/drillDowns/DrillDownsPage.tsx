// Dedicated Drill Downs page — lists saved drill-downs, opens the
// selected one with full AI re-generation + saved-pivotConfig overlay.
// Mirrors FullReportsPage.tsx structurally.

import { useState } from 'react';
import { useQuery, useMutation } from '@apollo/client';
import { Button, message, Spin } from 'antd';
import ReloadOutlined from '@ant-design/icons/ReloadOutlined';
import {
  SAVED_DRILL_DOWNS,
  DELETE_SAVED_DRILL_DOWN,
} from '@/apollo/client/graphql/drillDown';
import DrillDownListSider from './DrillDownListSider';
import SavedDrillDownViewer from './SavedDrillDownViewer';
import EmptyDrillDowns from './EmptyDrillDowns';

interface Props {
  initialSelectedId?: number | null;
}

// Untyped local shape until `yarn generate-gql` regenerates the SavedDrillDowns
// hook. Matches CommonSavedDrillDown fragment in apollo/client/graphql/drillDown.ts.
interface SavedDrillDownRaw {
  id: number;
  name: string;
  description?: string | null;
  threadResponseId: number;
  pivotConfig: any;
  drillStack?: any;
  rowsPerPage?: number | null;
}

export default function DrillDownsPage({ initialSelectedId }: Props) {
  const [selectedId, setSelectedId] = useState<number | null>(
    initialSelectedId ?? null,
  );

  const { data, loading, refetch } = useQuery(SAVED_DRILL_DOWNS, {
    fetchPolicy: 'cache-and-network',
    onCompleted: (result: any) => {
      const list: SavedDrillDownRaw[] = result?.savedDrillDowns || [];
      if (!selectedId && list.length > 0) {
        setSelectedId(list[list.length - 1].id);
      }
    },
  });
  const drillDowns: SavedDrillDownRaw[] =
    (data as any)?.savedDrillDowns || [];

  const [deleteSavedDrillDown] = useMutation(DELETE_SAVED_DRILL_DOWN, {
    refetchQueries: ['SavedDrillDowns'],
    onCompleted: (_data: any, query: any) => {
      message.success('Drill Down deleted.');
      const deletedId = (query?.variables as any)?.where?.id;
      if (deletedId === selectedId) {
        const remaining = drillDowns.filter((d) => d.id !== deletedId);
        setSelectedId(remaining.length > 0 ? remaining[0].id : null);
      }
    },
    onError: (err) => {
      console.error(err);
      message.error('Failed to delete Drill Down.');
    },
  });

  const handleDelete = (id: number) => {
    deleteSavedDrillDown({ variables: { where: { id } } });
  };

  const selected = drillDowns.find((d) => d.id === selectedId) || null;

  if (loading && drillDowns.length === 0) {
    return (
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          height: '100%',
        }}
      >
        <Spin size="large" />
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      {/* Header */}
      <div
        className="no-print"
        style={{
          padding: '12px 16px',
          borderBottom: '1px solid #f0f0f0',
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          flexShrink: 0,
        }}
      >
        <span style={{ fontWeight: 600, fontSize: 16 }}>Drill Downs</span>
        <div style={{ marginLeft: 'auto' }}>
          <Button
            icon={<ReloadOutlined />}
            onClick={() => refetch()}
            loading={loading}
            size="small"
          >
            Refresh list
          </Button>
        </div>
      </div>

      {/* Body */}
      <EmptyDrillDowns show={drillDowns.length === 0}>
        <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
          <DrillDownListSider
            drillDowns={drillDowns.map((d) => ({
              id: d.id,
              name: d.name,
              description: d.description,
            }))}
            selectedId={selectedId}
            onSelect={setSelectedId}
            onDelete={handleDelete}
          />
          {selected ? (
            <SavedDrillDownViewer
              key={selected.id}
              savedDrillDown={selected}
            />
          ) : (
            <div
              style={{
                flex: 1,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#bfbfbf',
              }}
            >
              Select a Drill Down from the list
            </div>
          )}
        </div>
      </EmptyDrillDowns>
    </div>
  );
}
