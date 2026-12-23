"use client";

import { Review } from "@/components/Review";
import { getChecks } from "@/lib/api";

export default function Page() {
  return <Review load={getChecks} empty="The two dictionaries have no open disagreements." />;
}
