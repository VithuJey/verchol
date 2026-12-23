"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [
  ["/", "Unclear roots"],
  ["/checks", "Disagreements"],
  ["/word", "Look up a word"],
] as const;

export function Nav() {
  const path = usePathname();
  return (
    <header className="nav">
      <span className="nav-name" lang="ta">வேர்ச்சொல்</span>
      <nav>
        {PAGES.map(([href, name]) => (
          <Link key={href} href={href} aria-current={path === href ? "page" : undefined}>
            {name}
          </Link>
        ))}
      </nav>
    </header>
  );
}
