"use client";

import React, { useMemo, useCallback, useEffect } from "react";
import { ReactFlow, MiniMap, Controls, Background, useNodesState, useEdgesState, addEdge, Node, Edge, ConnectionLineType, Position } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import dagre from "dagre";
import { Layers, FileText, Target, CornerDownRight } from "lucide-react";

// The types we expect from page.tsx (subset of what we need)
interface SupportingContent {
  keyword: string;
  search_intent: string;
}

interface TopicCluster {
  cluster_id: number;
  cluster_name: string;
  pillar_keyword: string;
  pillar_search_volume: number | null;
  supporting_content: SupportingContent[];
}

interface ClusterResponse {
  clusters: TopicCluster[];
}

interface TopicalMapProps {
  data: ClusterResponse;
}

const nodeWidth = 260;
const nodeHeight = 80;

const getLayoutedElements = (nodes: Node[], edges: Edge[], direction = "LR") => {
  const dagreGraph = new dagre.graphlib.Graph();
  dagreGraph.setDefaultEdgeLabel(() => ({}));
  
  const isHorizontal = direction === "LR";
  dagreGraph.setGraph({ rankdir: direction, nodesep: 50, ranksep: 80 });

  nodes.forEach((node) => {
    dagreGraph.setNode(node.id, { width: nodeWidth, height: nodeHeight });
  });

  edges.forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target);
  });

  dagre.layout(dagreGraph);

  nodes.forEach((node) => {
    const nodeWithPosition = dagreGraph.node(node.id);
    node.targetPosition = isHorizontal ? Position.Left : Position.Top;
    node.sourcePosition = isHorizontal ? Position.Right : Position.Bottom;
    node.position = {
      x: nodeWithPosition.x - nodeWidth / 2,
      y: nodeWithPosition.y - nodeHeight / 2,
    };
  });

  return { nodes, edges };
};

// Custom Node Components
const RootNode = ({ data }: any) => (
  <div className="bg-violet-600 border-2 border-violet-400 text-white p-4 rounded-xl shadow-lg w-[260px]">
    <div className="flex items-center gap-2 font-bold mb-1">
      <Layers size={18} />
      {data.label}
    </div>
    <div className="text-xs text-violet-200">Topical Map Root</div>
  </div>
);

const PillarNode = ({ data }: any) => (
  <div className="bg-[#1A1D21] border-2 border-emerald-500/50 text-white p-3 rounded-lg shadow-lg w-[260px]">
    <div className="flex items-center gap-2 font-bold text-sm mb-1.5 text-emerald-400">
      <Target size={16} />
      Pillar Content
    </div>
    <div className="font-semibold text-sm truncate">{data.label}</div>
    <div className="text-xs text-gray-500 mt-1">Vol: {data.volume || 0}</div>
  </div>
);

const SupportingNode = ({ data }: any) => (
  <div className="bg-gray-800 border border-gray-700 text-gray-200 p-3 rounded-lg w-[260px]">
    <div className="flex items-center gap-1.5 text-xs text-gray-400 mb-1">
      <CornerDownRight size={14} className="text-cyan-500" />
      Supporting
    </div>
    <div className="text-sm truncate">{data.label}</div>
  </div>
);

const nodeTypes = {
  rootNode: RootNode,
  pillarNode: PillarNode,
  supportingNode: SupportingNode,
};

export default function TopicalMapVisualization({ data }: TopicalMapProps) {
  // The memo below returns {nodes, edges}. Destructuring {initialNodes,
  // initialEdges} produced two `undefined`s, and the `as any` casts where they
  // are consumed hid it — the map could never render a single node.
  const { nodes: initialNodes, edges: initialEdges } = useMemo(() => {
    const nodes: Node[] = [];
    const edges: Edge[] = [];

    // Root node
    const rootId = "root";
    nodes.push({
      id: rootId,
      type: "rootNode",
      data: { label: "Website Content Cluster" },
      position: { x: 0, y: 0 },
    });

    data.clusters.forEach((cluster) => {
      const pillarId = `pillar-${cluster.cluster_id}`;
      
      // Pillar nodes
      nodes.push({
        id: pillarId,
        type: "pillarNode",
        data: {
          label: cluster.pillar_keyword,
          volume: cluster.pillar_search_volume,
        },
        position: { x: 0, y: 0 },
      });

      edges.push({
        id: `e-${rootId}-${pillarId}`,
        source: rootId,
        target: pillarId,
        type: "smoothstep",
        animated: true,
        style: { stroke: "#8B5CF6", strokeWidth: 2 },
      });

      // Supporting nodes
      cluster.supporting_content?.forEach((supp, idx) => {
        const suppId = `supp-${cluster.cluster_id}-${idx}`;
        nodes.push({
          id: suppId,
          type: "supportingNode",
          data: {
            label: supp.keyword,
            intent: supp.search_intent,
          },
          position: { x: 0, y: 0 },
        });

        edges.push({
          id: `e-${pillarId}-${suppId}`,
          source: pillarId,
          target: suppId,
          type: "default",
          style: { stroke: "#4B5563", strokeWidth: 1.5 },
        });
      });
    });

    return getLayoutedElements(nodes, edges, "LR");
  }, [data]);

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes as any);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges as any);

  // useNodesState/useEdgesState only read their argument on first render, so a
  // new `data` prop would otherwise keep showing the previously rendered map.
  useEffect(() => {
    setNodes(initialNodes as any);
    setEdges(initialEdges as any);
  }, [initialNodes, initialEdges, setNodes, setEdges]);

  const onConnect = useCallback((params: any) => setEdges((eds) => addEdge(params, eds)), [setEdges]);

  return (
    <div className="w-full h-[700px] bg-[#111315] rounded-xl border border-gray-800 overflow-hidden">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        nodeTypes={nodeTypes}
        connectionLineType={ConnectionLineType.SmoothStep}
        fitView
        className="bg-dot-pattern"
        minZoom={0.1}
      >
        <Background gap={20} color="#374151" />
        <Controls className="bg-gray-800 border-gray-700 fill-white" />
        <MiniMap nodeStrokeColor="#4B5563" nodeColor="#1F2937" maskColor="rgba(0, 0, 0, 0.4)" style={{ backgroundColor: "#111315" }} />
      </ReactFlow>
    </div>
  );
}
