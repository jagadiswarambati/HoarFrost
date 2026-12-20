import type { Metadata } from "next";
import archIndex from "../../../public/architecture/index.json";
import { ArchitectureViewer, type ArchitectureIndex } from "@/components/ArchitectureViewer";

export const metadata: Metadata = {
  title: "Architecture — Hoarfrost",
  description:
    "System design, operating limits, and architecture diagrams generated from ARCHITECTURE.md.",
};

export default function ArchitecturePage() {
  return <ArchitectureViewer data={archIndex as ArchitectureIndex} />;
}
