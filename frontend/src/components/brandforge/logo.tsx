import Link from 'next/link';
import Image from 'next/image';
import mainLogo from './brandforge_logo.png';

export function Logo() {
  return (
    <Link
      href="/"
      className="flex items-center gap-2"
      aria-label="BrandForge Home"
    >
      <Image src={mainLogo} alt="BrandForge Logo" width={48} height={48} />
      <span className="text-xl font-bold font-headline">BrandForge</span>
    </Link>
  );
}
