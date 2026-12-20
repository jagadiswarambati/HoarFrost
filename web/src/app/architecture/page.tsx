import type { Metadata } from "next";
import archIndex from "../../../public/architecture/index.json";
import { ArchitectureViewer, type ArchitectureIndex } from "@/components/ArchitectureViewer";

export const metadata: Metadata = {
  title: "How it works — Hoarfrost",
  description:
    "Architecture diagrams and numbered text descriptions generated from ARCHITECTURE.md.",
};

export default function ArchitecturePage() {
  return <ArchitectureViewer data={archIndex as ArchitectureIndex} />;
}
