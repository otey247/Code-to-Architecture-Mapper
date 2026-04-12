import {
  useMutation,
  useQueryClient,
  useSuspenseQuery,
} from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import { FolderOpen, Scan, Search } from "lucide-react"
import { Suspense } from "react"

import { ProjectsService, ScansService } from "@/client"
import AddProject from "@/components/Projects/AddProject"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

function getProjectsQueryOptions() {
  return {
    queryFn: () => ProjectsService.listProjects({ skip: 0, limit: 100 }),
    queryKey: ["projects"],
  }
}

export const Route = createFileRoute("/_layout/projects")({
  component: Projects,
  head: () => ({
    meta: [
      {
        title: "Projects - Code-to-Architecture Mapper",
      },
    ],
  }),
})

function ProjectCard({
  project,
}: {
  project: {
    id: string
    title: string
    description?: string | null
    primary_language?: string | null
    created_at?: string | null
  }
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()

  const scanMutation = useMutation({
    mutationFn: () => ScansService.triggerScan({ projectId: project.id }),
    onSuccess: () => {
      showSuccessToast("Scan triggered successfully")
      queryClient.invalidateQueries({ queryKey: ["scans", project.id] })
    },
    onError: handleError.bind(showErrorToast),
  })

  const formattedDate = project.created_at
    ? new Date(project.created_at).toLocaleDateString(undefined, {
        year: "numeric",
        month: "short",
        day: "numeric",
      })
    : null

  return (
    <Card className="flex flex-col">
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <FolderOpen className="h-5 w-5 text-muted-foreground shrink-0" />
            <CardTitle className="text-base truncate">
              {project.title}
            </CardTitle>
          </div>
          {project.primary_language && (
            <Badge variant="secondary" className="shrink-0 text-xs">
              {project.primary_language}
            </Badge>
          )}
        </div>
        {project.description && (
          <CardDescription className="line-clamp-2 mt-1">
            {project.description}
          </CardDescription>
        )}
      </CardHeader>
      <CardContent className="flex flex-col gap-3 pt-0 mt-auto">
        {formattedDate && (
          <p className="text-xs text-muted-foreground">
            Created {formattedDate}
          </p>
        )}
        <div className="flex gap-2">
          <Button
            size="sm"
            variant="outline"
            className="flex-1"
            onClick={() => scanMutation.mutate()}
            disabled={scanMutation.isPending}
          >
            <Scan className="mr-1.5 h-3.5 w-3.5" />
            {scanMutation.isPending ? "Scanning…" : "Scan Now"}
          </Button>
          <Button size="sm" className="flex-1" asChild>
            <Link to="/analysis/$projectId" params={{ projectId: project.id }}>
              View Analysis
            </Link>
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}

function ProjectsGridContent() {
  const { data: projects } = useSuspenseQuery(getProjectsQueryOptions())

  if (projects.data.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center text-center py-12">
        <div className="rounded-full bg-muted p-4 mb-4">
          <Search className="h-8 w-8 text-muted-foreground" />
        </div>
        <h3 className="text-lg font-semibold">No projects yet</h3>
        <p className="text-muted-foreground">
          Create a new project to get started
        </p>
      </div>
    )
  }

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
      {projects.data.map((project: import("@/client").ProjectPublic) => (
        <ProjectCard key={project.id} project={project} />
      ))}
    </div>
  )
}

function ProjectsGrid() {
  return (
    <Suspense
      fallback={
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 3 }).map((_, i) => (
            <Card key={i}>
              <CardHeader>
                <Skeleton className="h-5 w-32" />
                <Skeleton className="h-4 w-48 mt-1" />
              </CardHeader>
              <CardContent>
                <Skeleton className="h-8 w-full" />
              </CardContent>
            </Card>
          ))}
        </div>
      }
    >
      <ProjectsGridContent />
    </Suspense>
  )
}

function Projects() {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Projects</h1>
          <p className="text-muted-foreground">
            Manage your code repositories and architecture analyses
          </p>
        </div>
        <AddProject />
      </div>
      <ProjectsGrid />
    </div>
  )
}
