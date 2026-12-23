"use client";

import { Review } from "@/components/Review";
import { getQueue } from "@/lib/api";

export default function Page() {
  return <Review load={getQueue} empty="Nothing is waiting for you." />;
}
