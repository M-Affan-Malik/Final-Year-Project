import { Link } from 'react-router-dom';
import { Bot, FileText, Mic, BarChart3, Shield, Zap, ArrowRight, CheckCircle } from 'lucide-react';

const features = [
  { icon: FileText, title: 'Smart CV Parsing', desc: 'Automatically extract skills, experience, and education from any PDF resume using AI.' },
  { icon: Mic, title: 'AI-Powered Interviews', desc: 'Generate personalized questions and conduct asynchronous video interviews with TTS narration.' },
  { icon: BarChart3, title: 'Objective Scoring', desc: 'LLM-based evaluation with rubric-aligned scores, transcripts, and detailed feedback.' },
  { icon: Shield, title: 'Anti-Cheat Detection', desc: 'Monitor tab switches and suspicious activity during interviews for integrity.' },
  { icon: Zap, title: 'Instant Shortlists', desc: 'Rank candidates automatically and export reports for quick hiring decisions.' },
  { icon: CheckCircle, title: 'Fair & Unbiased', desc: 'Consistent evaluation criteria across all candidates, eliminating unconscious bias.' },
];

const steps = [
  { num: '01', title: 'Create a Job', desc: 'Post a job with title and description. The AI understands what skills matter.' },
  { num: '02', title: 'Upload CVs', desc: 'Bulk upload candidate resumes. Our parser extracts structured data automatically.' },
  { num: '03', title: 'AI Interviews', desc: 'Candidates receive secure links and complete video interviews on their own schedule.' },
  { num: '04', title: 'Review & Hire', desc: 'Get ranked shortlists with scores, transcripts, and evidence-backed recommendations.' },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-white">
      {/* Navbar */}
      <nav className="fixed top-0 w-full bg-white/80 backdrop-blur-md border-b border-slate-100 z-50">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-primary-600 flex items-center justify-center">
              <Bot className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-lg text-slate-900">AI Interviewer</span>
          </Link>
          <div className="flex items-center gap-3">
            <Link to="/login" className="text-sm font-medium text-slate-600 hover:text-slate-900 px-4 py-2">
              Sign In
            </Link>
            <Link to="/register" className="text-sm font-medium text-white bg-primary-600 hover:bg-primary-700 px-4 py-2 rounded-lg transition-colors">
              Get Started
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section className="pt-32 pb-20 px-6">
        <div className="max-w-4xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary-50 text-primary-700 text-sm font-medium mb-6">
            <Zap className="w-4 h-4" /> AI-Powered Recruitment Platform
          </div>
          <h1 className="text-5xl md:text-6xl font-extrabold text-slate-900 leading-tight tracking-tight">
            Hire Smarter with{' '}
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-primary-600 to-blue-500">
              AI Interviews
            </span>
          </h1>
          <p className="mt-6 text-lg text-slate-600 max-w-2xl mx-auto leading-relaxed">
            Automate your initial candidate screening with AI-generated questions,
            asynchronous video interviews, and objective scoring. Save time, reduce bias,
            and find the best talent faster.
          </p>
          <div className="mt-10 flex items-center justify-center gap-4">
            <Link
              to="/register"
              className="inline-flex items-center gap-2 px-6 py-3 bg-primary-600 text-white font-semibold rounded-xl hover:bg-primary-700 transition-colors shadow-lg shadow-primary-200"
            >
              Start Free Trial <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              to="/login"
              className="inline-flex items-center gap-2 px-6 py-3 bg-slate-100 text-slate-700 font-semibold rounded-xl hover:bg-slate-200 transition-colors"
            >
              Sign In
            </Link>
          </div>
        </div>
      </section>

      {/* Features Grid */}
      <section className="py-20 bg-slate-50 px-6">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl font-bold text-slate-900">Everything You Need to Screen Candidates</h2>
            <p className="mt-3 text-slate-600 max-w-xl mx-auto">
              From resume parsing to final shortlist, our platform handles the entire initial screening pipeline.
            </p>
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {features.map((f, i) => (
              <div key={i} className="bg-white rounded-xl p-6 border border-slate-200 hover:shadow-lg hover:border-primary-200 transition-all group">
                <div className="w-11 h-11 rounded-xl bg-primary-50 flex items-center justify-center mb-4 group-hover:bg-primary-100 transition-colors">
                  <f.icon className="w-5 h-5 text-primary-600" />
                </div>
                <h3 className="font-semibold text-slate-900 mb-2">{f.title}</h3>
                <p className="text-sm text-slate-600 leading-relaxed">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="py-20 px-6">
        <div className="max-w-5xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl font-bold text-slate-900">How It Works</h2>
            <p className="mt-3 text-slate-600">Four simple steps from job posting to hiring decision.</p>
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-8">
            {steps.map((s, i) => (
              <div key={i} className="relative">
                <span className="text-5xl font-extrabold text-primary-100">{s.num}</span>
                <h3 className="font-semibold text-slate-900 mt-2 mb-1">{s.title}</h3>
                <p className="text-sm text-slate-600">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="py-20 px-6 bg-gradient-to-br from-primary-600 to-blue-700">
        <div className="max-w-3xl mx-auto text-center">
          <h2 className="text-3xl font-bold text-white">Ready to Transform Your Hiring?</h2>
          <p className="mt-4 text-primary-100 text-lg">
            Join recruiters who are saving hours on candidate screening with AI-powered interviews.
          </p>
          <Link
            to="/register"
            className="mt-8 inline-flex items-center gap-2 px-8 py-3.5 bg-white text-primary-700 font-bold rounded-xl hover:bg-primary-50 transition-colors shadow-lg"
          >
            Get Started Free <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-10 px-6 bg-slate-900">
        <div className="max-w-6xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-primary-600 flex items-center justify-center">
              <Bot className="w-4 h-4 text-white" />
            </div>
            <span className="font-bold text-white">AI Interviewer</span>
          </div>
          <p className="text-sm text-slate-400">&copy; 2026 AI Interviewer. Built as FYP at FAST-NUCES Lahore.</p>
        </div>
      </footer>
    </div>
  );
}
