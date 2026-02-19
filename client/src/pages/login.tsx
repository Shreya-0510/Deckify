import { Button } from "@/components/ui/button";
import { File, ArrowRight } from "lucide-react";

export default function Login() {
  return (
    <div className="min-h-screen bg-background flex flex-col md:flex-row">
      {/* Hero Section */}
      <div className="flex-1 bg-slate-900 text-white relative overflow-hidden flex flex-col justify-center p-12 lg:p-24">
        {/* Background Pattern */}
        <div className="absolute inset-0 bg-[url('https://images.unsplash.com/photo-1550751827-4bd374c3f58b?q=80&w=2070&auto=format&fit=crop')] bg-cover bg-center opacity-10 mix-blend-overlay"></div>
        <div className="absolute inset-0 bg-gradient-to-br from-blue-900/50 to-slate-900/90"></div>
        
        <div className="relative z-10 max-w-lg">
          <div className="w-16 h-16 bg-blue-500/20 rounded-2xl flex items-center justify-center backdrop-blur-sm mb-8 border border-blue-500/30">
            <File className="w-8 h-8 text-blue-400" />
          </div>
          
          <h1 className="text-5xl font-bold font-display tracking-tight mb-6 leading-tight">
            Automate your <br/>
            <span className="text-blue-400">Executive Decks</span>
          </h1>
          
          <p className="text-lg text-slate-300 leading-relaxed mb-8">
            Stop wasting hours on PowerPoint. Deckify ingests your team's updates and 
            generates beautiful, standardized presentations in seconds.
          </p>

          <div className="flex gap-4 text-sm font-medium text-slate-400">
            <div className="flex items-center gap-2">
              <div className="w-1 h-1 bg-blue-400 rounded-full"></div>
              AI-Powered Extraction
            </div>
            <div className="flex items-center gap-2">
              <div className="w-1 h-1 bg-blue-400 rounded-full"></div>
              Smart Templates
            </div>
            <div className="flex items-center gap-2">
              <div className="w-1 h-1 bg-blue-400 rounded-full"></div>
              Instant Export
            </div>
          </div>
        </div>
      </div>

      {/* Login Section */}
      <div className="w-full md:w-[480px] bg-background flex flex-col justify-center p-8 lg:p-12 border-l border-border">
        <div className="max-w-sm w-full mx-auto space-y-8">
          <div className="text-center">
            <h2 className="text-2xl font-bold tracking-tight">Welcome back</h2>
            <p className="text-muted-foreground mt-2">Sign in to your corporate account</p>
          </div>

          <div className="space-y-4">
            <Button 
              size="lg" 
              className="w-full h-12 text-base shadow-lg hover:shadow-primary/20 transition-all duration-300"
              onClick={() => window.location.href = "/api/login"}
            >
              Sign In with Replit
              <ArrowRight className="w-4 h-4 ml-2" />
            </Button>
            
            <p className="text-xs text-center text-muted-foreground">
              By signing in, you agree to our Terms of Service and Privacy Policy.
              <br/>This is an internal tool for authorized personnel only.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
