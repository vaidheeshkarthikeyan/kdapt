import { Button, Empty } from 'antd';
import FileTextOutlined from '@ant-design/icons/FileTextOutlined';

interface Props {
  show: boolean;
  children?: React.ReactNode;
}

export default function EmptyReports({ show, children }: Props) {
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
        image={<FileTextOutlined style={{ fontSize: 48, color: '#bfbfbf' }} />}
        imageStyle={{ height: 60 }}
        description={
          <span style={{ color: '#8c8c8c' }}>
            No saved reports yet.
            <br />
            Open any chat response, go to the <strong>Report</strong> tab, and
            click <strong>Save to Reports</strong>.
          </span>
        }
      />
    </div>
  );
}
