import type { ColumnDef } from "@tanstack/react-table"

import type { ProjectPublic } from "@/client"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"

function formatDate(dateStr: string | null | undefined) {
  if (!dateStr) return "—"
  return new Date(dateStr).toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  })
}

export const columns: ColumnDef<ProjectPublic>[] = [
  {
    accessorKey: "title",
    header: "Title",
    cell: ({ row }) => (
      <span className="font-medium">{row.original.title}</span>
    ),
  },
  {
    accessorKey: "description",
    header: "Description",
    cell: ({ row }) => {
      const description = row.original.description
      return (
        <span
          className={cn(
            "max-w-xs truncate block text-muted-foreground",
            !description && "italic",
          )}
        >
          {description || "No description"}
        </span>
      )
    },
  },
  {
    accessorKey: "primary_language",
    header: "Language",
    cell: ({ row }) => {
      const lang = row.original.primary_language
      if (!lang) return <span className="text-muted-foreground italic">—</span>
      return <Badge variant="secondary">{lang}</Badge>
    },
  },
  {
    id: "status",
    header: "Status",
    cell: () => (
      <Badge variant="outline" className="text-muted-foreground">
        No scans
      </Badge>
    ),
  },
  {
    accessorKey: "created_at",
    header: "Created",
    cell: ({ row }) => (
      <span className="text-muted-foreground text-sm">
        {formatDate(row.original.created_at)}
      </span>
    ),
  },
]
