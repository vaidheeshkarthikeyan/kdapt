interface Props {
  size?: number;
  color?: string;
}

export const Logo = (props: Props) => {
  const { color: _color = 'var(--gray-9)', size = 30 } = props;
  return (
    <svg
      style={{ width: size, height: 'auto' }}
      viewBox="0 0 30 30"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      shapeRendering="geometricPrecision"
    >
      <image
        href="/images/KDAPT_LOGO-CHATBALL.png"
        x="0"
        y="0"
        width="30"
        height="30"
        preserveAspectRatio="xMidYMid meet"
      />
    </svg>
  );
};
