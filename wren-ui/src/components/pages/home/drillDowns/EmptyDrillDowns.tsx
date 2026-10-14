import { Empty } from 'antd';
import ApartmentOutlined from '@ant-design/icons/ApartmentOutlined';

interface Props {
  show: boolean;
  children?: React.ReactNode;
}

export default function EmptyDrillDowns({ show, children }: Props) {
  if (!show) return <>{children}</>;

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        height: '100%',
        padding: '48px 24px',
      }}
    >
      <Empty
        image={
          <ApartmentOutlined style={{ fontSize: 48, color: '#bfbfbf' }} />
        }
        imageStyle={{ height: 60 }}
        description={
          <span style={{ color: '#8c8c8c' }}>
            No saved Drill Downs yet.
            <br />
            Open any chat response, go to the <strong>Drill Down</strong> tab,
            and click <strong>Save to Drill Downs</strong>.
          </span>
        }
      />
    </div>
  );
}
