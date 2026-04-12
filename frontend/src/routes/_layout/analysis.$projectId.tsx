import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle,
  Clock,
  RefreshCw,
  Scan,
  XCircle,
} from "lucide-react"
import { useCallback, useEffect, useMemo, useRef, useState } from "react"

import {
  AnalysisService,
  type ArchitectureEdgePublic,
  type ArchitectureNodePublic,
  ProjectsService,
  type ScanRunPublic,
  ScansService,
  type SmellFindingPublic,
} from "@/client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

export const Route = createFileRoute("/_layout/analysis/$projectId")({
  component: AnalysisWorkspace,
  head: () => ({
    meta: [{ title: "Analysis - Code-to-Architecture Mapper" }],
  }),
})

// ── Node colours ──────────────────────────────────────────────────────────────
const NODE_COLORS: Record<string, string> = {
  package: "#3B82F6",
  module: "#6B7280",
  database: "#10B981",
  external: "#8B5CF6",
  service: "#F59E0B",
}
const DEFAULT_COLOR = "#94A3B8"

const NODE_W = 140
const NODE_H = 40
const SVG_PAD = 60

// ── Simple layout helper ──────────────────────────────────────────────────────
interface PositionedNode extends ArchitectureNodePublic {
  x: number
  y: number
}

function layoutNodes(nodes: ArchitectureNodePublic[]): PositionedNode[] {
  if (nodes.length === 0) return []

  const byType: Record<string, ArchitectureNodePublic[]> = {}
  for (const n of nodes) {
    if (!byType[n.node_type]) byType[n.node_type] = []
    byType[n.node_type].push(n)
  }

  const positioned: PositionedNode[] = []
  const typeOrder = ["package", "service", "module", "database", "external"]
  const allTypes = [
    ...typeOrder.filter((t) => byType[t]),
    ...Object.keys(byType).filter((t) => !typeOrder.includes(t)),
  ]

  const cx = 500
  const cy = 350
  const ringRadii = [180, 280, 380]

  let ringIdx = 0
  for (const type of allTypes) {
    const group = byType[type] ?? []
    const radius = ringRadii[Math.min(ringIdx, ringRadii.length - 1)]
    group.forEach((node, i) => {
      const angle = (2 * Math.PI * i) / group.length - Math.PI / 2
      positioned.push({
        ...node,
        x: cx + radius * Math.cos(angle) - NODE_W / 2,
        y: cy + radius * Math.sin(angle) - NODE_H / 2,
      })
    })
    ringIdx++
  }

  return positioned
}

// ── Architecture Graph (SVG) ──────────────────────────────────────────────────
function ArchitectureGraph({
  nodes,
  edges,
}: {
  nodes: ArchitectureNodePublic[]
  edges: ArchitectureEdgePublic[]
}) {
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [offset, setOffset] = useState({ x: 0, y: 0 })
  const [scale, setScale] = useState(1)
  const isPanning = useRef(false)
  const lastPos = useRef({ x: 0, y: 0 })

  const positioned = useMemo(() => layoutNodes(nodes), [nodes])

  const nodeMap = useMemo(() => {
    const m: Record<string, PositionedNode> = {}
    for (const n of positioned) m[n.id] = n
    return m
  }, [positioned])

  const handleWheel = useCallback((e: React.WheelEvent) => {
    e.preventDefault()
    setScale((s) => Math.min(3, Math.max(0.2, s - e.deltaY * 0.001)))
  }, [])

  const handleMouseDown = (e: React.MouseEvent) => {
    if (e.button !== 0) return
    isPanning.current = true
    lastPos.current = { x: e.clientX, y: e.clientY }
  }
  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isPanning.current) return
    setOffset((o) => ({
      x: o.x + e.clientX - lastPos.current.x,
      y: o.y + e.clientY - lastPos.current.y,
    }))
    lastPos.current = { x: e.clientX, y: e.clientY }
  }
  const handleMouseUp = () => {
    isPanning.current = false
  }

  if (nodes.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-muted-foreground text-sm">
        No architecture data available for this scan.
      </div>
    )
  }

  return (
    <svg
      role="img"
      aria-label="Architecture dependency graph"
      className="w-full h-full cursor-grab active:cursor-grabbing select-none"
      onWheel={handleWheel}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
    >
      <defs>
        <marker
          id="arrowhead"
          markerWidth="8"
          markerHeight="6"
          refX="8"
          refY="3"
          orient="auto"
        >
          <polygon points="0 0, 8 3, 0 6" fill="#94A3B8" />
        </marker>
      </defs>
      <g transform={`translate(${offset.x},${offset.y}) scale(${scale})`}>
        {/* Edges */}
        {edges.map((edge) => {
          const src = nodeMap[edge.source_node_id]
          const tgt = nodeMap[edge.target_node_id]
          if (!src || !tgt) return null
          const x1 = src.x + NODE_W / 2
          const y1 = src.y + NODE_H / 2
          const x2 = tgt.x + NODE_W / 2
          const y2 = tgt.y + NODE_H / 2
          return (
            <g key={edge.id}>
              <line
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke="#94A3B8"
                strokeWidth={1.5}
                strokeOpacity={0.6}
                markerEnd="url(#arrowhead)"
              />
              {edge.label && (
                <text
                  x={(x1 + x2) / 2}
                  y={(y1 + y2) / 2 - 4}
                  textAnchor="middle"
                  fontSize={10}
                  fill="#94A3B8"
                >
                  {edge.label}
                </text>
              )}
            </g>
          )
        })}

        {/* Nodes */}
        {positioned.map((node) => {
          const color = NODE_COLORS[node.node_type] ?? DEFAULT_COLOR
          const isSelected = selectedId === node.id
          return (
            // biome-ignore lint/a11y/useSemanticElements: SVG <g> cannot be replaced with <button>; role="button" is the correct ARIA pattern for interactive SVG elements
            <g
              key={node.id}
              transform={`translate(${node.x + SVG_PAD},${node.y + SVG_PAD})`}
              onClick={() => setSelectedId(isSelected ? null : node.id)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault()
                  setSelectedId(isSelected ? null : node.id)
                }
              }}
              role="button"
              tabIndex={0}
              aria-pressed={isSelected}
              aria-label={`${isSelected ? "Deselect" : "Select"} node ${node.display_name} (${node.node_type})`}
              style={{ cursor: "pointer" }}
            >
              <rect
                width={NODE_W}
                height={NODE_H}
                rx={6}
                fill={color}
                fillOpacity={0.15}
                stroke={color}
                strokeWidth={isSelected ? 2.5 : 1.5}
                strokeOpacity={isSelected ? 1 : 0.7}
              />
              <text
                x={NODE_W / 2}
                y={NODE_H / 2 + 1}
                textAnchor="middle"
                dominantBaseline="middle"
                fontSize={11}
                fontWeight={500}
                fill={color}
              >
                {node.display_name.length > 18
                  ? `${node.display_name.slice(0, 16)}…`
                  : node.display_name}
              </text>
              <text
                x={NODE_W / 2}
                y={NODE_H + 12}
                textAnchor="middle"
                fontSize={9}
                fill="#94A3B8"
              >
                {node.node_type}
              </text>
            </g>
          )
        })}
      </g>
    </svg>
  )
}

// ── Severity badge ────────────────────────────────────────────────────────────
const SEVERITY_CLASSES: Record<string, string> = {
  critical: "bg-red-100 text-red-700 border-red-200",
  high: "bg-orange-100 text-orange-700 border-orange-200",
  medium: "bg-yellow-100 text-yellow-700 border-yellow-200",
  low: "bg-green-100 text-green-700 border-green-200",
}

function SeverityBadge({ severity }: { severity: string }) {
  const cls =
    SEVERITY_CLASSES[severity.toLowerCase()] ?? "bg-muted text-muted-foreground"
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${cls}`}
    >
      {severity}
    </span>
  )
}

// ── Smell panel ───────────────────────────────────────────────────────────────
function SmellPanel({ smells }: { smells: SmellFindingPublic[] }) {
  if (smells.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-muted-foreground text-sm gap-2 p-4">
        <CheckCircle className="h-8 w-8 text-green-500" />
        <p>No architecture smells found</p>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-3 p-4 overflow-y-auto h-full">
      {smells.map((smell) => (
        <Card key={smell.id} className="shadow-none border">
          <CardHeader className="p-3 pb-1">
            <div className="flex items-start justify-between gap-2">
              <CardTitle className="text-sm font-medium leading-snug">
                {smell.title}
              </CardTitle>
              <SeverityBadge severity={smell.severity} />
            </div>
          </CardHeader>
          <CardContent className="p-3 pt-1">
            <p className="text-xs text-muted-foreground">{smell.description}</p>
            {smell.rationale && (
              <p className="text-xs text-muted-foreground mt-1 italic">
                {smell.rationale}
              </p>
            )}
            <Badge variant="outline" className="mt-2 text-xs">
              {smell.smell_type}
            </Badge>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

// ── Scan status icon ──────────────────────────────────────────────────────────
function ScanStatusIcon({ status }: { status: string }) {
  switch (status.toLowerCase()) {
    case "completed":
      return <CheckCircle className="h-4 w-4 text-green-500" />
    case "running":
    case "pending":
      return <Clock className="h-4 w-4 text-yellow-500 animate-pulse" />
    case "failed":
      return <XCircle className="h-4 w-4 text-red-500" />
    default:
      return <AlertTriangle className="h-4 w-4 text-muted-foreground" />
  }
}

// ── Main workspace ────────────────────────────────────────────────────────────
function AnalysisWorkspace() {
  const { projectId } = Route.useParams()
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()

  const [activeScanId, setActiveScanId] = useState<string | null>(null)

  const { data: project, isLoading: projectLoading } = useQuery({
    queryKey: ["projects", projectId],
    queryFn: () => ProjectsService.getProject({ projectId }),
  })

  const { data: scansData, isLoading: scansLoading } = useQuery({
    queryKey: ["scans", projectId],
    queryFn: () => ScansService.listScans({ projectId, skip: 0, limit: 20 }),
  })

  // Auto-select the latest scan
  useEffect(() => {
    if (scansData?.data && scansData.data.length > 0 && !activeScanId) {
      setActiveScanId(scansData.data[0].id)
    }
  }, [scansData, activeScanId])

  // Poll status while a scan is running
  const activeScan = scansData?.data.find(
    (s: ScanRunPublic) => s.id === activeScanId,
  )
  const isRunning =
    activeScan?.status === "running" || activeScan?.status === "pending"

  useQuery({
    queryKey: ["scan-status", activeScanId],
    queryFn: () => ScansService.getScanStatus({ scanId: activeScanId! }),
    enabled: !!activeScanId && isRunning,
    refetchInterval: 3000,
    select: (data) => {
      if (data.status === "completed" || data.status === "failed") {
        queryClient.invalidateQueries({ queryKey: ["scans", projectId] })
        queryClient.invalidateQueries({ queryKey: ["graph", activeScanId] })
        queryClient.invalidateQueries({ queryKey: ["smells", activeScanId] })
      }
      return data
    },
  })

  const { data: graphData, isLoading: graphLoading } = useQuery({
    queryKey: ["graph", activeScanId],
    queryFn: () => AnalysisService.getGraph({ scanId: activeScanId! }),
    enabled: !!activeScanId && activeScan?.status === "completed",
  })

  const { data: smellsData, isLoading: smellsLoading } = useQuery({
    queryKey: ["smells", activeScanId],
    queryFn: () => AnalysisService.getSmells({ scanId: activeScanId! }),
    enabled: !!activeScanId && activeScan?.status === "completed",
  })

  const triggerScanMutation = useMutation({
    mutationFn: () => ScansService.triggerScan({ projectId }),
    onSuccess: (newScan) => {
      showSuccessToast("Scan triggered successfully")
      queryClient.invalidateQueries({ queryKey: ["scans", projectId] })
      setActiveScanId(newScan.id)
    },
    onError: handleError.bind(showErrorToast),
  })

  return (
    <div className="flex flex-col gap-4 h-[calc(100vh-6rem)]">
      {/* Header */}
      <div className="flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="icon" asChild>
            <Link to="/projects">
              <ArrowLeft className="h-4 w-4" />
            </Link>
          </Button>
          <div>
            {projectLoading ? (
              <Skeleton className="h-6 w-48" />
            ) : (
              <h1 className="text-xl font-bold tracking-tight">
                {project?.title ?? "Analysis"}
              </h1>
            )}
            <p className="text-sm text-muted-foreground">
              Architecture analysis workspace
            </p>
          </div>
        </div>
        <Button
          onClick={() => triggerScanMutation.mutate()}
          disabled={triggerScanMutation.isPending || isRunning}
        >
          {triggerScanMutation.isPending || isRunning ? (
            <RefreshCw className="mr-2 h-4 w-4 animate-spin" />
          ) : (
            <Scan className="mr-2 h-4 w-4" />
          )}
          {isRunning ? "Scanning…" : "New Scan"}
        </Button>
      </div>

      {/* Scan history + workspace */}
      <div className="flex gap-4 flex-1 min-h-0">
        {/* Left: scan list */}
        <div className="w-52 shrink-0 flex flex-col gap-2">
          <p className="text-xs font-semibold uppercase text-muted-foreground tracking-wider px-1">
            Scan Runs
          </p>
          <div className="flex flex-col gap-1 overflow-y-auto">
            {scansLoading
              ? Array.from({ length: 3 }).map((_, i) => (
                  <Skeleton key={i} className="h-14 w-full rounded-md" />
                ))
              : scansData?.data.map((scan: ScanRunPublic) => (
                  <button
                    type="button"
                    key={scan.id}
                    onClick={() => setActiveScanId(scan.id)}
                    className={`text-left px-3 py-2 rounded-md border text-sm transition-colors ${
                      activeScanId === scan.id
                        ? "border-primary bg-primary/5 text-primary"
                        : "border-transparent hover:bg-muted"
                    }`}
                  >
                    <div className="flex items-center gap-1.5 font-medium">
                      <ScanStatusIcon status={scan.status} />
                      <span className="capitalize">{scan.status}</span>
                    </div>
                    {scan.created_at && (
                      <p className="text-xs text-muted-foreground mt-0.5">
                        {new Date(scan.created_at).toLocaleString(undefined, {
                          month: "short",
                          day: "numeric",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </p>
                    )}
                  </button>
                ))}
            {!scansLoading && (!scansData || scansData.data.length === 0) && (
              <p className="text-xs text-muted-foreground px-1">
                No scans yet. Run a scan to get started.
              </p>
            )}
          </div>
        </div>

        {/* Centre: graph */}
        <div className="flex-1 border rounded-lg overflow-hidden relative bg-muted/20 min-h-0">
          {!activeScanId && (
            <div className="flex items-center justify-center h-full text-muted-foreground text-sm">
              Select or trigger a scan to view the architecture graph.
            </div>
          )}
          {activeScanId && activeScan?.status !== "completed" && (
            <div className="flex flex-col items-center justify-center h-full gap-3 text-muted-foreground text-sm">
              {isRunning ? (
                <>
                  <RefreshCw className="h-8 w-8 animate-spin text-primary" />
                  <p>Scan in progress…</p>
                </>
              ) : activeScan?.status === "failed" ? (
                <>
                  <XCircle className="h-8 w-8 text-destructive" />
                  <p>Scan failed</p>
                  {activeScan.error_summary && (
                    <p className="text-xs max-w-sm text-center">
                      {activeScan.error_summary}
                    </p>
                  )}
                </>
              ) : null}
            </div>
          )}
          {activeScanId &&
            activeScan?.status === "completed" &&
            (graphLoading ? (
              <div className="flex items-center justify-center h-full">
                <Skeleton className="h-3/4 w-3/4 rounded-lg" />
              </div>
            ) : (
              <ArchitectureGraph
                nodes={graphData?.nodes ?? []}
                edges={graphData?.edges ?? []}
              />
            ))}
        </div>

        {/* Right: smells panel */}
        <div className="w-72 shrink-0 border rounded-lg flex flex-col overflow-hidden">
          <div className="px-4 py-3 border-b shrink-0">
            <h2 className="text-sm font-semibold">Architecture Smells</h2>
            {smellsData && (
              <p className="text-xs text-muted-foreground">
                {smellsData.count} finding
                {smellsData.count !== 1 ? "s" : ""}
              </p>
            )}
          </div>
          <div className="flex-1 min-h-0">
            {!activeScanId || activeScan?.status !== "completed" ? (
              <div className="flex items-center justify-center h-full text-muted-foreground text-xs p-4 text-center">
                Run a completed scan to see smell findings.
              </div>
            ) : smellsLoading ? (
              <div className="p-4 flex flex-col gap-3">
                {Array.from({ length: 3 }).map((_, i) => (
                  <Skeleton key={i} className="h-20 w-full" />
                ))}
              </div>
            ) : (
              <SmellPanel smells={smellsData?.data ?? []} />
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
