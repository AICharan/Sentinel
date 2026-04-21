import { Background, Controls, MiniMap, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { GraphEdge, GraphNode } from "../types";

function statusColor(status: string) {
  if (status === "impacted") return "#fb7185";
  if (status === "consumer") return "#38bdf8";
  return "#8bf0cf";
}

export function DependencyGraph({ nodes, edges }: { nodes: GraphNode[]; edges: GraphEdge[] }) {
  const flowNodes: Node[] = nodes.map((node, index) => ({
    id: node.id,
    position: { x: (index % 3) * 230, y: Math.floor(index / 3) * 150 },
    data: { label: node.id },
    style: {
      background: "#ffffff",
      color: "#1e293b",
      border: `1px solid ${statusColor(node.status)}`,
      borderRadius: 18,
      padding: 14,
      width: 180,
    },
  }));
  const flowEdges: Edge[] = edges.map((edge, index) => ({
    id: `${edge.source}-${edge.target}-${index}`,
    source: edge.source,
    target: edge.target,
    label: edge.label,
    style: { stroke: "#8ea8ff" },
    labelStyle: { fill: "#cbd5e1" },
  }));
  return (
    <div className="panel h-[380px]">
      <div className="mb-3">
        <h3 className="section-title">Dependency Graph</h3>
        <p className="text-sm text-slate-500">Impact overlay across the ETL dependency map.</p>
      </div>
      <ReactFlow nodes={flowNodes} edges={flowEdges} fitView>
        <MiniMap />
        <Controls />
        <Background />
      </ReactFlow>
    </div>
  );
}
