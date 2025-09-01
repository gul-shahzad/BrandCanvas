import Link from 'next/link';
import { BrandForgeIcon } from '@/components/icons';

export function Logo() {
  return (
    <Link
      href="/"
      className="flex items-center gap-2"
      aria-label="BrandForge Home"
    >
      <BrandForgeIcon className="h-8 w-8 text-primary" />
      <span className="text-xl font-bold font-headline">BrandForge</span>
    </Link>
  );
}
