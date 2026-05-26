import { useAuth } from "@/hooks/use-auth";
import { Layout } from "@/components/layout-sidebar";
import { StatsCard } from "@/components/ui/stats-card";
import { GenerateDeckModal } from "@/components/generate-deck-modal";
import { 
  BarChart3, 
  Briefcase, 
  FileCheck, 
  TrendingUp, 
  Clock,
  ArrowRight,
  FileText
} from "lucide-react";
import { useProjects } from "@/hooks/use-projects";
import { useTemplates } from "@/hooks/use-templates";
import { useUpdates } from "@/hooks/use-ingestion";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Link } from "wouter";
import { Button } from "@/components/ui/button";
import { format } from "date-fns";

export default function Dashboard() {
  const { user } = useAuth();
  const { data: projects } = useProjects();
  const { data: templates } = useTemplates();
  const { data: updates } = useUpdates();

  // Calculate stats
  const activeProjects = projects?.length || 0;
  const totalTemplates = templates?.length || 0;
  const recentUpdates = updates?.slice(0, 5) || [];
  const totalUpdates = updates?.length || 0;

  return (
    <Layout>
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-8">
        <div>
          <h1 className="text-3xl font-bold font-display tracking-tight text-foreground">
            Welcome back, {user?.firstName}
          </h1>
          <p className="text-muted-foreground mt-1">
            Here's what's happening with your decks today.
          </p>
        </div>
        <GenerateDeckModal />
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatsCard
          title="Active Projects"
          value={activeProjects}
          icon={Briefcase}
          trend="+2"
          trendUp={true}
          description="from last month"
        />
        <StatsCard
          title="Total Templates"
          value={totalTemplates}
          icon={FileCheck}
          description="Available for use"
        />
        <StatsCard
          title="Data Updates"
          value={totalUpdates}
          icon={BarChart3}
          trend="+12%"
          trendUp={true}
          description="Ingested this week"
        />
        <StatsCard
          title="System Status"
          value="Online"
          icon={TrendingUp}
          description="All systems operational"
          className="border-l-4 border-l-green-500"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Recent Updates Feed */}
        <Card className="lg:col-span-2 shadow-sm border-border/60">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="text-lg font-semibold">Recent Project Updates</CardTitle>
            <Link href="/logs">
              <Button variant="ghost" size="sm" className="gap-1">
                View All <ArrowRight className="w-4 h-4" />
              </Button>
            </Link>
          </CardHeader>
          <CardContent>
            {recentUpdates.length === 0 ? (
              <div className="text-center py-12 text-muted-foreground">
                <Clock className="w-12 h-12 mx-auto mb-3 opacity-20" />
                <p>No recent updates found</p>
              </div>
            ) : (
              <div className="space-y-6">
                {recentUpdates.map((update) => (
                  <div key={update.id} className="flex gap-4 items-start group">
                    <div className="mt-1 w-2 h-2 rounded-full bg-primary ring-4 ring-primary/10 group-hover:bg-primary/80 transition-colors" />
                    <div className="flex-1">
                      <div className="flex justify-between items-start">
                        <h4 className="text-sm font-semibold text-foreground">
                          {update.department} Update
                        </h4>
                        <span className="text-xs text-muted-foreground whitespace-nowrap ml-2">
                          {format(new Date(update.date), "MMM d, yyyy")}
                        </span>
                      </div>
                      <p className="text-sm text-muted-foreground mt-1 line-clamp-2">
                        Confidence Score: {update.confidenceScore}% • Received via ingestion
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Quick Templates List */}
        <Card className="shadow-sm border-border/60">
          <CardHeader>
            <CardTitle className="text-lg font-semibold">Available Templates</CardTitle>
          </CardHeader>
          <CardContent>
            {templates && templates.length > 0 ? (
              <div className="space-y-4">
                {templates.slice(0, 4).map((template) => (
                  <div 
                    key={template.id} 
                    className="flex items-center gap-3 p-3 rounded-lg border border-border bg-card/50 hover:bg-accent/50 transition-colors cursor-default"
                  >
                    <div className="w-10 h-10 rounded-md bg-blue-50 dark:bg-blue-900/20 flex items-center justify-center text-blue-600 dark:text-blue-400">
                      <FileText className="w-5 h-5" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium truncate">{template.name}</p>
                      <p className="text-xs text-muted-foreground">PPTX Template</p>
                    </div>
                  </div>
                ))}
                <Link href="/templates">
                  <Button variant="outline" className="w-full mt-2">Manage Templates</Button>
                </Link>
              </div>
            ) : (
              <div className="text-center py-8 text-muted-foreground">
                <p>No templates uploaded yet.</p>
                <Link href="/templates">
                  <Button variant="ghost" className="mt-2">Upload your first one</Button>
                </Link>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}
