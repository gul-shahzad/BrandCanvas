import Link from 'next/link';
import Image from 'next/image';
import mainLogo from './brandforge_logo.png';

export function Logo() {
  return (
    <Link
      href="/"
      className="flex items-center gap-2"
      aria-label="Brand Canvas Home"
    >
      <Image src={mainLogo} alt="Brand Canvas Logo" width={24} height={24} />
      <span className="text-xl font-bold font-headline">Brand Canvas</span>
    </Link>
  );
}
