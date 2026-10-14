import { DividerSectionConfig } from '../types';

interface Props {
  config: DividerSectionConfig;
}

export default function DividerSectionRenderer({ config }: Props) {
  const thickness = Math.max(1, config.thickness || 1);
  const color = config.color || '#d9d9d9';
  return (
    <hr
      style={{
        border: 0,
        borderTopStyle: config.style || 'solid',
        borderTopWidth: thickness,
        borderTopColor: color,
        margin: '16px 0',
      }}
    />
  );
}
