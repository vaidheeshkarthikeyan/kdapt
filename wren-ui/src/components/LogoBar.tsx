import Image from 'next/image';

export default function LogoBar() {
  return (
    <Image
      src="/images/KDAPT-LOGO-BIG.png"
      alt="KDAPT"
      width={125}
      height={30}
    />
  );
}
