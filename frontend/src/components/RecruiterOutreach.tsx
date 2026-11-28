import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  Briefcase,
  Building,
  Check,
  CheckCircle2,
  ChevronDown,
  Clock,
  Copy,
  ExternalLink,
  FileText,
  Mail,
  MapPin,
  Paperclip,
  Phone,
  RefreshCw,
  Search,
  Send,
  Settings,
  Sparkles,
  Upload,
  User,
  Users,
  X,
} from 'lucide-react';
import {
  craftPitchFromJd,
  fetchCompanyPositions,
  fetchCompanyRecruiters,
  fetchEmailSettings,
  fetchOutreachHistory,
  fetchTemplates,
  findRecruiter,
  parseResumeAndGeneratePitch,
  saveEmailSettings,
  saveVerifiedContact,
  sendOutreachEmail,
  testSmtp,
} from '../api';
import {
  CandidateProfile,
  CompanyRecruiterItem,
  CompanyStudentPosition,
  EmailSettings,
  OutreachLogItem,
  OutreachTemplate,
  RecruiterContactResult,
} from '../types';

interface RecruiterOutreachProps {
  initialRecruiterEmail?: string;
  initialCompany?: string;
  initialPosition?: string;
  onClose?: () => void;
}

export const RecruiterOutreach: React.FC<RecruiterOutreachProps> = ({
  initialRecruiterEmail = '',
  initialCompany = '',
  initialPosition = 'Software Engineering Intern',
}) => {
  // Search state
  const [searchName, setSearchName] = useState('');
  const [searchCompany, setSearchCompany] = useState(initialCompany);
  const [isSearching, setIsSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searchResult, setSearchResult] = useState<RecruiterContactResult | null>(null);
  const [companyRecruiters, setCompanyRecruiters] = useState<CompanyRecruiterItem[]>([]);
  const [isLoadingRecruiters, setIsLoadingRecruiters] = useState(false);
  const [activeApiSource, setActiveApiSource] = useState<string>('built_in');
  const [copiedEmail, setCopiedEmail] = useState<string | null>(null);
  const [customEmailInput, setCustomEmailInput] = useState('');
  const [isSavingCustomEmail, setIsSavingCustomEmail] = useState(false);
  const [customEmailSavedMsg, setCustomEmailSavedMsg] = useState<string | null>(null);

  // Company student positions
  const [companyPositions, setCompanyPositions] = useState<CompanyStudentPosition[]>([]);
  const [isLoadingPositions, setIsLoadingPositions] = useState(false);
  const [selectedPositionObj, setSelectedPositionObj] = useState<CompanyStudentPosition | null>(null);
  const [isCustomRole, setIsCustomRole] = useState(false);
  const [isCraftingJdPitch, setIsCraftingJdPitch] = useState(false);
  const [pitchCraftedSuccess, setPitchCraftedSuccess] = useState<{
    position: string;
    recruiter: string;
    matchedSkills: string[];
    source: string;
  } | null>(null);

  // Composer state
  const [recipientEmail, setRecipientEmail] = useState(initialRecruiterEmail);
  const [recipientName, setRecipientName] = useState('');
  const [companyName, setCompanyName] = useState(initialCompany);
  const [targetPosition, setTargetPosition] = useState(initialPosition);
  const [subject, setSubject] = useState('');
  const [bodyText, setBodyText] = useState('');
  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [isParsingResume, setIsParsingResume] = useState(false);
  const [parsedProfile, setParsedProfile] = useState<CandidateProfile | null>(null);
  const [isSending, setIsSending] = useState(false);
  const [sendStatus, setSendStatus] = useState<{ type: 'success' | 'error'; message: string } | null>(null);

  // Templates & History state
  const [templates, setTemplates] = useState<OutreachTemplate[]>([]);
  const [selectedTemplateId, setSelectedTemplateId] = useState<string>('');
  const [history, setHistory] = useState<OutreachLogItem[]>([]);
  const [activeTab, setActiveTab] = useState<'composer' | 'history'>('composer');

  // Settings modal state
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [settings, setSettings] = useState<EmailSettings>({
    sender_name: '',
    sender_email: '',
    smtp_host: 'smtp.gmail.com',
    smtp_port: 587,
    smtp_user: '',
    smtp_password: '',
    use_tls: true,
    hunter_api_key: '',
    google_cse_api_key: '',
    google_cse_cx: '',
    serpapi_key: '',
    gemini_api_key: '',
  });
  const [isTestingSmtp, setIsTestingSmtp] = useState(false);
  const [smtpFeedback, setSmtpFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(null);

  // Load initial templates, settings & history
  useEffect(() => {
    fetchTemplates()
      .then((tpls) => {
        setTemplates(tpls);
        if (tpls.length > 0) {
          setSelectedTemplateId(tpls[0].id);
          applyTemplate(tpls[0], recipientName, companyName, targetPosition);
        }
      })
      .catch(console.error);

    fetchEmailSettings().then(setSettings).catch(console.error);
    fetchOutreachHistory().then(setHistory).catch(console.error);

    if (initialCompany) {
      loadCompanyPositions(initialCompany);
      loadCompanyRecruiters(initialCompany);
    }
  }, []);

  // Fetch open student roles for a company
  const loadCompanyPositions = async (comp: string) => {
    if (!comp.trim()) return;
    setIsLoadingPositions(true);
    try {
      const pos = await fetchCompanyPositions(comp.trim());
      setCompanyPositions(pos);
      if (pos.length > 0) {
        const match = pos.find((p) => p.title.toLowerCase() === targetPosition.toLowerCase());
        if (match) {
          setSelectedPositionObj(match);
        } else if (!targetPosition || targetPosition === 'Software Engineering Intern' || !isCustomRole) {
          setSelectedPositionObj(pos[0]);
          setTargetPosition(pos[0].title);
        }
      }
    } catch (e) {
      console.error('Failed loading company positions:', e);
    } finally {
      setIsLoadingPositions(false);
    }
  };

  // Fetch recruiters list for a company
  const loadCompanyRecruiters = async (comp: string) => {
    if (!comp.trim()) return;
    setIsLoadingRecruiters(true);
    try {
      const res = await fetchCompanyRecruiters(comp.trim());
      setCompanyRecruiters(res.recruiters);
      setActiveApiSource(res.api_source);
      if (res.recruiters.length > 0 && !recipientEmail) {
        const topR = res.recruiters[0];
        setRecipientName(topR.name);
        setRecipientEmail(topR.email || topR.work_email || '');
      }
    } catch (e) {
      console.error('Failed loading company recruiters:', e);
    } finally {
      setIsLoadingRecruiters(false);
    }
  };

  // Template applier with target position support
  const applyTemplate = (
    tpl: OutreachTemplate,
    rName: string,
    cName: string,
    pos: string,
    profileOverride?: CandidateProfile | null
  ) => {
    const prof = profileOverride ?? parsedProfile;
    const rDisplay = rName.trim() ? rName.split(' ')[0] : 'Hiring Team';
    const cDisplay = cName.trim() || 'your company';
    const posDisplay = pos.trim() || 'Software Engineering Intern';
    const candNameDisplay = prof?.name || localStorage.getItem('jobh_cand_name') || 'Candidate';
    const candCollegeDisplay = prof?.college || localStorage.getItem('jobh_cand_college') || 'Tier-1 Engineering College';
    const candBranchDisplay = prof?.branch || localStorage.getItem('jobh_cand_branch') || 'Computer Science & Engineering';
    const skillsDisplay = prof?.key_skills?.length ? prof.key_skills.join(', ') : 'Python, React, TypeScript, Node.js, DSA';

    let subj = tpl.subject
      .replace(/{company}/g, cDisplay)
      .replace(/{target_position}/g, posDisplay)
      .replace(/{candidate_name}/g, candNameDisplay)
      .replace(/{candidate_college}/g, candCollegeDisplay);

    let body = tpl.body
      .replace(/{recruiter_name}/g, rDisplay)
      .replace(/{company}/g, cDisplay)
      .replace(/{target_position}/g, posDisplay)
      .replace(/{candidate_name}/g, candNameDisplay)
      .replace(/{candidate_college}/g, candCollegeDisplay)
      .replace(/{candidate_branch}/g, candBranchDisplay)
      .replace(/{key_skills}/g, skillsDisplay)
      .replace(/{projects_summary}/g, prof?.top_projects?.length ? prof.top_projects.join('; ') : 'Production web apps & AI agents')
      .replace(/{candidate_email}/g, prof?.email || settings.sender_email || 'student@college.edu')
      .replace(/{candidate_phone}/g, prof?.phone || '+91-XXXXXXXXXX')
      .replace(/{github_url}/g, prof?.github_url || 'https://github.com')
      .replace(/{linkedin_url}/g, prof?.linkedin_url || 'https://linkedin.com')
      .replace(/{portfolio_url}/g, prof?.portfolio_url || 'https://portfolio.dev')
      .replace(/{grad_year}/g, prof?.batch_year || '2026/2027');

    setSubject(subj);
    setBodyText(body);
  };

  // Trigger tailored application generation from JD and Resume
  const triggerJdAndResumePitch = async (
    pos: CompanyStudentPosition | null,
    rName: string,
    cName: string,
    customProfile?: CandidateProfile | null
  ) => {
    const roleTitle = pos ? pos.title : targetPosition;
    const rDisplayName = rName || recipientName || 'Hiring Team';
    const compDisplayName = cName || companyName || searchCompany;
    const prof = customProfile !== undefined ? customProfile : parsedProfile;

    setIsCraftingJdPitch(true);
    try {
      const pitchResult = await craftPitchFromJd({
        company: compDisplayName,
        target_position: roleTitle,
        recruiter_name: rDisplayName,
        job_id: pos?.id,
        candidate_profile: prof,
      });

      if (pitchResult.suggested_subject) {
        setSubject(pitchResult.suggested_subject);
      }
      if (pitchResult.suggested_body) {
        setBodyText(pitchResult.suggested_body);
      }

      setPitchCraftedSuccess({
        position: roleTitle,
        recruiter: rDisplayName,
        matchedSkills: pitchResult.matched_skills || [],
        source: pitchResult.source || 'smart_jd_matcher',
      });
    } catch (err: any) {
      console.error('JD Pitch Generation notice:', err);
      const currTpl = templates.find((t) => t.id === selectedTemplateId) || templates[0];
      if (currTpl) {
        applyTemplate(currTpl, rDisplayName, compDisplayName, roleTitle, prof);
      }
    } finally {
      setIsCraftingJdPitch(false);
    }
  };

  // Select a recruiter from the list to pitch
  const handleSelectRecruiter = async (recruiter: CompanyRecruiterItem) => {
    setRecipientName(recruiter.name);
    const chosenEmail = recruiter.email || recruiter.work_email || '';
    setRecipientEmail(chosenEmail);
    const cName = recruiter.company || searchCompany;
    setCompanyName(cName);

    try {
      const pos = await fetchCompanyPositions(cName.trim());
      setCompanyPositions(pos);
      let chosenPos = selectedPositionObj;
      if (pos.length > 0) {
        chosenPos = pos[0];
        setSelectedPositionObj(pos[0]);
        setTargetPosition(pos[0].title);
        setIsCustomRole(false);
      }
      await triggerJdAndResumePitch(chosenPos, recruiter.name, cName);
    } catch (e) {
      console.error('Failed loading company positions for recruiter:', e);
      await triggerJdAndResumePitch(selectedPositionObj, recruiter.name, cName);
    }
  };

  // Perform Recruiter Search & Load 3rd/4th Year Roles
  const handleSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!searchCompany.trim()) {
      setSearchError('Please enter a company name or domain (e.g. Meesho, CRED, Swiggy, Google).');
      return;
    }
    setSearchError(null);
    setIsSearching(true);
    try {
      const [res, recResult] = await Promise.all([
        findRecruiter(searchName.trim(), searchCompany.trim()),
        fetchCompanyRecruiters(searchCompany.trim()).catch(() => null),
      ]);

      setSearchResult(res);
      setCompanyName(res.company);

      if (recResult) {
        setCompanyRecruiters(recResult.recruiters);
        setActiveApiSource(recResult.api_source);
      } else if (res.company_recruiters) {
        setCompanyRecruiters(res.company_recruiters);
      }

      if (searchName.trim()) {
        setRecipientName(res.name);
        if (res.predicted_emails.length > 0) {
          setRecipientEmail(res.predicted_emails[0].email);
        }
      } else if (recResult?.recruiters && recResult.recruiters.length > 0) {
        const topR = recResult.recruiters[0];
        setRecipientName(topR.name);
        setRecipientEmail(topR.email || topR.work_email || '');
      }

      // Load all 3rd/4th year positions
      loadCompanyPositions(res.company);

      // Re-apply pitch template
      const currTpl = templates.find((t) => t.id === selectedTemplateId) || templates[0];
      if (currTpl) {
        const rName = searchName.trim() || (recResult?.recruiters && recResult.recruiters.length > 0 ? recResult.recruiters[0].name : 'Hiring Team');
        applyTemplate(currTpl, rName, res.company, targetPosition);
      }
    } catch (err: any) {
      setSearchError(err.message || 'Error resolving recruiter contact details');
    } finally {
      setIsSearching(false);
    }
  };

  // Handle Resume Upload & Automatic Pitch Generation
  const handleResumeUpload = async (file: File) => {
    setResumeFile(file);
    setIsParsingResume(true);
    setSendStatus(null);
    try {
      const fd = new FormData();
      fd.append('resume_file', file, file.name);
      fd.append('company', companyName);
      fd.append('target_position', targetPosition);
      fd.append('recruiter_name', recipientName || 'Hiring Team');

      const pitchResult = await parseResumeAndGeneratePitch(fd);
      setParsedProfile(pitchResult.profile);

      // Store in localStorage for quick reuse
      if (pitchResult.profile.name) localStorage.setItem('jobh_cand_name', pitchResult.profile.name);
      if (pitchResult.profile.college) localStorage.setItem('jobh_cand_college', pitchResult.profile.college);
      if (pitchResult.profile.branch) localStorage.setItem('jobh_cand_branch', pitchResult.profile.branch);

      // If user hasn't set up sender email yet, pre-populate with candidate email from resume
      if (!settings.sender_email && pitchResult.profile.email) {
        setSettings((prev) => ({
          ...prev,
          sender_email: pitchResult.profile.email,
          sender_name: pitchResult.profile.name || prev.sender_name,
          smtp_user: pitchResult.profile.email,
        }));
      }

      // Auto-update subject and tailored email description!
      setSubject(pitchResult.suggested_subject);
      setBodyText(pitchResult.suggested_body);

      // Now tailor pitch from selected JD and parsed resume
      await triggerJdAndResumePitch(selectedPositionObj, recipientName, companyName, pitchResult.profile);

      setSendStatus({
        type: 'success',
        message: `Resume parsed! Customized pitch crafted for ${pitchResult.profile.name || 'you'} targeting ${targetPosition} at ${companyName || 'the company'}.`,
      });
    } catch (err: any) {
      console.error('Resume parsing failed:', err);
      setSendStatus({
        type: 'error',
        message: err.message || 'Failed to parse resume text. Resume will still be attached when sending.',
      });
    } finally {
      setIsParsingResume(false);
    }
  };

  const handleSelectPosition = async (pos: CompanyStudentPosition) => {
    setSelectedPositionObj(pos);
    setTargetPosition(pos.title);
    const cName = pos.company || companyName || searchCompany;
    setCompanyName(cName);

    await triggerJdAndResumePitch(pos, recipientName, cName);
  };

  const handleCopy = (val: string) => {
    navigator.clipboard.writeText(val);
    setCopiedEmail(val);
    setTimeout(() => setCopiedEmail(null), 1500);
  };

  const handleAddCustomEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!customEmailInput.trim() || !customEmailInput.includes('@')) return;
    const cleanMail = customEmailInput.trim().toLowerCase();
    setIsSavingCustomEmail(true);
    setCustomEmailSavedMsg(null);
    try {
      await saveVerifiedContact({
        recruiter_name: searchName || recipientName || 'Recruiter',
        company_name: searchCompany || companyName || 'Company',
        email: cleanMail,
        source: 'Google Search / LinkedIn Hiring Post',
        notes: 'Direct recruiter email added by candidate',
      });
      setRecipientEmail(cleanMail);
      const recName = searchName || recipientName || 'Recruiter';
      setCompanyRecruiters((prev) => [
        {
          name: recName,
          company: searchCompany || companyName || 'Company',
          role_title: 'Campus / Technical Recruiter',
          email: cleanMail,
          work_email: cleanMail,
          source: 'Candidate Added & Verified',
          confidence: 'verified',
          notes: 'Direct recruiter email added by candidate',
        },
        ...prev.filter((r) => r.email !== cleanMail),
      ]);
      if (searchResult) {
        setSearchResult({
          ...searchResult,
          predicted_emails: [
            {
              email: cleanMail,
              pattern: 'direct_verified_hiring_email',
              confidence: 100,
              is_mx_valid: true,
              source: 'Verified Public Hiring Email',
              is_pattern_verified: true,
            },
            ...searchResult.predicted_emails.filter((p) => p.email !== cleanMail),
          ],
        });
      }
      setCustomEmailSavedMsg(`Added & selected ${cleanMail} as verified!`);
      setCustomEmailInput('');
      setTimeout(() => setCustomEmailSavedMsg(null), 3000);
    } catch (err: any) {
      console.error('Failed saving custom email:', err);
    } finally {
      setIsSavingCustomEmail(false);
    }
  };

  // Dispatch Email via SMTP
  const handleSendEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recipientEmail.trim()) {
      setSendStatus({ type: 'error', message: 'Recipient email is required.' });
      return;
    }
    if (!subject.trim() || !bodyText.trim()) {
      setSendStatus({ type: 'error', message: 'Subject and email body cannot be empty.' });
      return;
    }

    if (!settings.smtp_user || (!settings.smtp_password && !settings.has_password)) {
      setSendStatus({
        type: 'error',
        message: 'Sender email not configured. Please set up your Gmail / Outlook in Email Settings.',
      });
      setIsSettingsOpen(true);
      return;
    }

    setIsSending(true);
    setSendStatus(null);

    try {
      const fd = new FormData();
      fd.append('to_email', recipientEmail.trim());
      fd.append('to_name', recipientName.trim());
      fd.append('company', companyName.trim());
      fd.append('subject', subject.trim());
      fd.append('body_text', bodyText.trim());

      if (resumeFile) {
        fd.append('resume_file', resumeFile, resumeFile.name);
      }

      await sendOutreachEmail(fd);
      setSendStatus({
        type: 'success',
        message: `Cold pitch & resume successfully delivered to ${recipientEmail} from ${settings.sender_email}!`,
      });

      const updatedHistory = await fetchOutreachHistory();
      setHistory(updatedHistory);
    } catch (err: any) {
      setSendStatus({
        type: 'error',
        message: err.message || 'Failed to dispatch email. Check SMTP settings or recipient address.',
      });
    } finally {
      setIsSending(false);
    }
  };

  const handleTestSmtp = async () => {
    setIsTestingSmtp(true);
    setSmtpFeedback(null);
    try {
      await testSmtp(settings);
      setSmtpFeedback({ type: 'success', message: 'Connection & authentication verified successfully!' });
    } catch (err: any) {
      setSmtpFeedback({ type: 'error', message: err.message || 'Authentication failed. Check your App Password.' });
    } finally {
      setIsTestingSmtp(false);
    }
  };

  const handleSaveSettings = async () => {
    try {
      await saveEmailSettings(settings);
      setSmtpFeedback({ type: 'success', message: 'Settings saved.' });
      setTimeout(() => {
        setIsSettingsOpen(false);
        setSmtpFeedback(null);
      }, 1000);
    } catch (err: any) {
      setSmtpFeedback({ type: 'error', message: err.message });
    }
  };

  return (
    <div className="flex-1 max-w-7xl w-full mx-auto p-4 flex flex-col gap-4 font-sans">
      {/* Top Banner & Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-3.5 rounded border border-zinc-200 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-emerald-600" />
            <h1 className="text-sm font-bold text-zinc-900 tracking-tight">Recruiter Finder & Resume-Powered Cold Mailer</h1>
          </div>
          <p className="text-xs text-zinc-500 mt-0.5">
            Discover verified recruiter emails, see all roles open for 3rd/4th years, and upload your resume to auto-design customized pitches.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {/* Tab Navigation */}
          <div className="inline-flex rounded border border-zinc-200 bg-zinc-50 p-0.5 text-xs">
            <button
              onClick={() => setActiveTab('composer')}
              className={`rounded px-2.5 py-1 font-medium transition-colors ${
                activeTab === 'composer' ? 'bg-zinc-900 text-white' : 'text-zinc-600 hover:text-zinc-900'
              }`}
            >
              Cold Mailer
            </button>
            <button
              onClick={() => setActiveTab('history')}
              className={`rounded px-2.5 py-1 font-medium transition-colors ${
                activeTab === 'history' ? 'bg-zinc-900 text-white' : 'text-zinc-600 hover:text-zinc-900'
              }`}
            >
              History ({history.length})
            </button>
          </div>

          {/* Email Settings Modal Trigger */}
          <button
            onClick={() => setIsSettingsOpen(true)}
            className="flex items-center gap-1.5 rounded border border-zinc-200 bg-white px-2.5 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-50 shadow-xs"
            title="Configure SMTP sender (Gmail App Password / Custom)"
          >
            <Settings className="h-3.5 w-3.5 text-zinc-500" />
            <span>Email Settings</span>
            {settings.has_password && (
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" title="Configured" />
            )}
          </button>
        </div>
      </div>

      {activeTab === 'composer' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          {/* LEFT COLUMN: Recruiter Finder & Company 3rd/4th Year Roles (5 cols) */}
          <div className="lg:col-span-5 flex flex-col gap-4">
            {/* Search Box */}
            <div className="bg-white rounded border border-zinc-200 p-4 shadow-xs">
              <h2 className="text-xs font-semibold text-zinc-900 uppercase tracking-wider mb-2.5 flex items-center gap-1.5">
                <Search className="h-3.5 w-3.5 text-zinc-500" />
                Find Recruiter Contacts
              </h2>

              <form onSubmit={handleSearch} className="flex flex-col gap-2.5">
                <div>
                  <label className="block text-[11px] font-semibold text-zinc-900 mb-1">
                    Company Name or Domain <span className="text-emerald-600 font-bold">*</span>
                  </label>
                  <div className="relative">
                    <Building className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-zinc-400" />
                    <input
                      type="text"
                      required
                      placeholder="e.g. Meesho, Swiggy, CRED, Razorpay, or Google"
                      value={searchCompany}
                      onChange={(e) => {
                        setSearchCompany(e.target.value);
                        setCompanyName(e.target.value);
                      }}
                      className="w-full h-8.5 pl-8 pr-2 text-xs rounded border border-zinc-200 focus:outline-none focus:border-zinc-400 bg-zinc-50/50 font-medium"
                    />
                  </div>
                </div>

                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="block text-[11px] font-semibold text-zinc-600">
                      Recruiter Full Name <span className="text-zinc-400 font-normal">(Optional)</span>
                    </label>
                    <span className="text-[10px] text-zinc-400">Leave blank to browse all recruiters</span>
                  </div>
                  <div className="relative">
                    <User className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-zinc-400" />
                    <input
                      type="text"
                      placeholder="e.g. Arshia Verma (or leave blank to see all)"
                      value={searchName}
                      onChange={(e) => setSearchName(e.target.value)}
                      className="w-full h-8 pl-8 pr-2 text-xs rounded border border-zinc-200 focus:outline-none focus:border-zinc-400 bg-zinc-50/50"
                    />
                  </div>
                </div>

                {searchError && (
                  <div className="p-2 bg-red-50 border border-red-200 rounded text-[11px] text-red-700 flex items-start gap-1.5">
                    <AlertCircle className="h-3.5 w-3.5 flex-shrink-0 mt-0.5" />
                    <span>{searchError}</span>
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-1">
                  <button
                    type="submit"
                    disabled={isSearching}
                    className="h-8.5 bg-zinc-900 text-white hover:bg-zinc-800 rounded font-medium text-xs flex items-center justify-center gap-1.5 transition-colors disabled:opacity-50 shadow-2xs"
                  >
                    {isSearching ? (
                      <>
                        <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                        <span>Finding Recruiters...</span>
                      </>
                    ) : (
                      <>
                        <Search className="h-3.5 w-3.5" />
                        <span>Find Recruiters & Roles</span>
                      </>
                    )}
                  </button>

                  <a
                    href={`https://www.google.com/search?q=${encodeURIComponent(`site:linkedin.com/in ("recruiter" OR "talent acquisition" OR "university") "${searchCompany || 'Company'}"`)}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="h-8.5 border border-zinc-200 hover:border-zinc-300 bg-white hover:bg-zinc-50 text-zinc-700 rounded font-medium text-xs flex items-center justify-center gap-1.5 transition-colors shadow-2xs"
                    title="Search Google for LinkedIn recruiter profiles at this company"
                  >
                    <ExternalLink className="h-3.5 w-3.5 text-blue-600" />
                    <span>Google LinkedIn Recruiters</span>
                  </a>
                </div>
              </form>
            </div>

            {/* COMPANY RECRUITERS DIRECTORY (DISCOVERED OR SEEDED) */}
            {(companyRecruiters.length > 0 || isLoadingRecruiters) && (
              <div className="bg-white rounded border border-zinc-200 p-4 shadow-xs flex flex-col gap-3">
                <div className="flex items-center justify-between border-b border-zinc-100 pb-2">
                  <div className="flex items-center gap-2">
                    <Users className="h-4 w-4 text-emerald-600" />
                    <div>
                      <h3 className="text-xs font-bold text-zinc-900">
                        Recruiters at {companyName || searchCompany}
                      </h3>
                      <p className="text-[10px] text-zinc-500">
                        {companyRecruiters.length} talent acquisition {companyRecruiters.length === 1 ? 'member' : 'members'} found
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-1.5 text-[10px]">
                    {activeApiSource === 'hunter_io' ? (
                      <span className="bg-emerald-50 text-emerald-700 border border-emerald-200 px-2 py-0.5 rounded font-mono font-semibold">
                        Hunter.io Live API
                      </span>
                    ) : activeApiSource === 'google_cse' ? (
                      <span className="bg-blue-50 text-blue-700 border border-blue-200 px-2 py-0.5 rounded font-mono font-semibold">
                        Google Search API
                      </span>
                    ) : (
                      <span className="bg-zinc-100 text-zinc-700 border border-zinc-200 px-2 py-0.5 rounded font-mono">
                        Verified Talent Pool
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex flex-col gap-2">
                  {companyRecruiters.map((r, idx) => {
                    const isSelected = recipientEmail === r.email || recipientName === r.name;
                    return (
                      <div
                        key={`${r.name}-${r.email}-${idx}`}
                        className={`p-2.5 rounded border text-xs transition-colors flex flex-col gap-1.5 ${
                          isSelected
                            ? 'border-emerald-500 bg-emerald-50/50 shadow-2xs'
                            : 'border-zinc-200 hover:border-zinc-300 bg-white'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <div className="flex items-center gap-1.5">
                              <span className="font-bold text-zinc-900">{r.name}</span>
                              {r.confidence === 'verified' && (
                                <span className="bg-emerald-100 text-emerald-800 text-[9px] px-1.5 py-0.2 rounded font-semibold">
                                  Verified
                                </span>
                              )}
                            </div>
                            <span className="text-[11px] text-zinc-600 font-medium block">
                              {r.role_title}
                            </span>
                            {r.notes && (
                              <span className="text-[10px] text-zinc-400 block mt-0.5">
                                {r.notes}
                              </span>
                            )}
                          </div>

                          <button
                            type="button"
                            onClick={() => handleSelectRecruiter(r)}
                            className={`flex-shrink-0 text-xs px-2.5 py-1 rounded font-semibold transition-colors flex items-center gap-1 shadow-2xs ${
                              isSelected
                                ? 'bg-emerald-600 text-white'
                                : 'bg-zinc-900 text-white hover:bg-zinc-800'
                            }`}
                          >
                            {isSelected ? (
                              <>
                                <Check className="h-3 w-3" />
                                <span>Selected</span>
                              </>
                            ) : (
                              <>
                                <span>Select & Pitch</span>
                              </>
                            )}
                          </button>
                        </div>

                        <div className="flex items-center justify-between border-t border-zinc-100 pt-1.5 mt-0.5 text-[11px]">
                          <div className="flex items-center gap-1.5 font-mono">
                            <Mail className="h-3 w-3 text-zinc-400" />
                            <span className="text-zinc-800 font-semibold">{r.email || r.work_email}</span>
                            <button
                              type="button"
                              onClick={() => handleCopy(r.email || r.work_email || '')}
                              className="text-zinc-400 hover:text-zinc-600 p-0.5"
                              title="Copy email"
                            >
                              {copiedEmail === (r.email || r.work_email) ? (
                                <Check className="h-3 w-3 text-emerald-600" />
                              ) : (
                                <Copy className="h-3 w-3" />
                              )}
                            </button>
                          </div>

                          {r.linkedin_url && (
                            <a
                              href={r.linkedin_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-[10px] text-blue-600 hover:underline flex items-center gap-0.5"
                            >
                              <span>LinkedIn</span>
                              <ExternalLink className="h-2.5 w-2.5" />
                            </a>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>

                {/* Direct Google & LinkedIn Quick Find Links */}
                <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-zinc-100 text-[11px]">
                  <a
                    href={`https://www.google.com/search?q=${encodeURIComponent(`"${companyName || searchCompany}" campus recruiter OR "talent acquisition" email`)}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-blue-600 hover:underline flex items-center gap-1 text-[11px]"
                  >
                    <ExternalLink className="h-3 w-3" />
                    <span>Search more {companyName || searchCompany} recruiters on Google</span>
                  </a>
                </div>
              </div>
            )}

            {/* Recruiter Email Verification Results */}
            {searchResult && (
              <div className="bg-white rounded border border-zinc-200 p-4 shadow-xs flex flex-col gap-3">
                <div className="flex items-center justify-between border-b border-zinc-100 pb-2">
                  <div>
                    <h3 className="text-xs font-bold text-zinc-900">{searchResult.name}</h3>
                    <p className="text-[11px] text-zinc-500">{searchResult.company} · {searchResult.domain}</p>
                  </div>
                  {searchResult.is_mx_valid ? (
                    <span className="inline-flex items-center gap-1 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 px-2 py-0.5 text-[10px] font-medium">
                      <Check className="h-3 w-3 text-emerald-600" />
                      MX Verified Server
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded bg-amber-50 text-amber-800 border border-amber-200 px-2 py-0.5 text-[10px] font-medium">
                      Unverified MX
                    </span>
                  )}
                </div>

                {/* Direct Verified Hiring Emails (Google / LinkedIn / Public Postings) */}
                {(() => {
                  const directEmails = searchResult.predicted_emails.filter(
                    (pe) => pe.confidence === 100 || pe.pattern.includes('direct') || pe.source.includes('public') || pe.email.endsWith('@gmail.com')
                  );
                  const corporateEmails = searchResult.predicted_emails.filter(
                    (pe) => !directEmails.some((d) => d.email === pe.email)
                  );

                  return (
                    <div className="flex flex-col gap-3">
                      {directEmails.length > 0 && (
                        <div>
                          <div className="flex items-center justify-between mb-1.5">
                            <span className="text-[11px] font-bold text-emerald-900 uppercase tracking-wider flex items-center gap-1">
                              Direct Verified Hiring Email (Real / Found Online)
                            </span>
                            <span className="text-[10px] text-zinc-400">Click to select</span>
                          </div>

                          <div className="flex flex-col gap-1.5">
                            {directEmails.map((pe) => {
                              const isSelected = recipientEmail === pe.email;
                              return (
                                <div
                                  key={pe.email}
                                  onClick={() => setRecipientEmail(pe.email)}
                                  className={`flex items-center justify-between p-2 rounded border text-xs cursor-pointer transition-colors ${
                                    isSelected
                                      ? 'border-emerald-500 bg-emerald-50/70 shadow-2xs'
                                      : 'border-emerald-200 hover:border-emerald-300 bg-emerald-50/30'
                                  }`}
                                >
                                  <div className="flex flex-col">
                                    <div className="flex items-center gap-1.5">
                                      <span className="font-mono text-zinc-900 font-bold">{pe.email}</span>
                                      <span className="bg-emerald-200 text-emerald-900 text-[9px] px-1.5 py-0.2 rounded font-semibold">
                                        100% Real Email
                                      </span>
                                    </div>
                                    <span className="text-[10px] text-emerald-700">Source: {pe.source}</span>
                                  </div>

                                  <div className="flex items-center gap-2">
                                    <button
                                      type="button"
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        handleCopy(pe.email);
                                      }}
                                      className="text-zinc-400 hover:text-zinc-700 p-1"
                                      title="Copy email"
                                    >
                                      {copiedEmail === pe.email ? (
                                        <Check className="h-3.5 w-3.5 text-emerald-600" />
                                      ) : (
                                        <Copy className="h-3.5 w-3.5" />
                                      )}
                                    </button>
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      )}

                      {/* Corporate Domain Naming Conventions */}
                      <div>
                        <div className="flex items-center justify-between mb-1.5">
                          <span className="text-[11px] font-semibold text-zinc-600 uppercase tracking-wider">
                            Corporate Work Email Permutations
                          </span>
                          <span className="text-[10px] text-zinc-400">Naming convention predictions</span>
                        </div>

                        <div className="flex flex-col gap-1.5">
                          {corporateEmails.map((pe) => {
                            const isSelected = recipientEmail === pe.email;
                            return (
                              <div
                                key={pe.email}
                                onClick={() => setRecipientEmail(pe.email)}
                                className={`flex items-center justify-between p-2 rounded border text-xs cursor-pointer transition-colors ${
                                  isSelected
                                    ? 'border-blue-500 bg-blue-50/60'
                                    : 'border-zinc-200 hover:border-zinc-300 hover:bg-zinc-50'
                                }`}
                              >
                                <div className="flex flex-col">
                                  <div className="flex items-center gap-1.5">
                                    <span className="font-mono text-zinc-900 font-medium">{pe.email}</span>
                                    {pe.is_pattern_verified && (
                                      <span className="bg-emerald-100 text-emerald-800 text-[9px] px-1 rounded font-semibold">
                                        Verified Pattern
                                      </span>
                                    )}
                                  </div>
                                  <span className="text-[10px] text-zinc-400">Pattern: {pe.pattern}</span>
                                </div>

                                <div className="flex items-center gap-2">
                                  <span
                                    className={`text-[10px] font-mono px-1.5 py-0.5 rounded font-semibold ${
                                      pe.confidence >= 90
                                        ? 'bg-emerald-100 text-emerald-800'
                                        : 'bg-zinc-100 text-zinc-700'
                                    }`}
                                  >
                                    {pe.confidence}%
                                  </span>

                                  <button
                                    type="button"
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      handleCopy(pe.email);
                                    }}
                                    className="text-zinc-400 hover:text-zinc-700 p-1"
                                    title="Copy email"
                                  >
                                    {copiedEmail === pe.email ? (
                                      <Check className="h-3.5 w-3.5 text-emerald-600" />
                                    ) : (
                                      <Copy className="h-3.5 w-3.5" />
                                    )}
                                  </button>
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>

                      {/* Paste & Add Custom / Google Found Email */}
                      <div className="pt-2 border-t border-zinc-100">
                        <span className="text-[11px] font-semibold text-zinc-700 block mb-1">
                          Found another direct email on Google/LinkedIn? Add it:
                        </span>
                        <form onSubmit={handleAddCustomEmail} className="flex items-center gap-1.5">
                          <input
                            type="email"
                            placeholder="e.g. arshiawork22@gmail.com"
                            value={customEmailInput}
                            onChange={(e) => setCustomEmailInput(e.target.value)}
                            className="flex-1 h-7 px-2 text-xs rounded border border-zinc-200 focus:outline-none focus:border-zinc-400 font-mono"
                          />
                          <button
                            type="submit"
                            disabled={isSavingCustomEmail || !customEmailInput.trim()}
                            className="h-7 px-2.5 bg-zinc-800 hover:bg-zinc-900 text-white text-[11px] font-medium rounded transition-colors disabled:opacity-50"
                          >
                            {isSavingCustomEmail ? 'Adding...' : 'Add & Select'}
                          </button>
                        </form>
                        {customEmailSavedMsg && (
                          <span className="text-[10px] text-emerald-700 font-medium mt-1 block">
                            {customEmailSavedMsg}
                          </span>
                        )}
                        <p className="text-[10px] text-zinc-400 mt-1">
                          In India, recruiters frequently use dedicated hiring Gmails on LinkedIn posts. Any address you add is saved for future student lookups.
                        </p>
                      </div>
                    </div>
                  );
                })()}

                {/* Direct Verified Phone Numbers */}
                {searchResult.phone_numbers.length > 0 && (
                  <div>
                    <span className="text-[11px] font-semibold text-zinc-600 uppercase tracking-wider block mb-1">
                      Direct Recruiter Contact Phone
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {searchResult.phone_numbers.map((phone) => (
                        <div
                          key={phone}
                          className="inline-flex items-center gap-1.5 bg-amber-50 text-amber-900 border border-amber-200 px-2 py-1 rounded text-xs font-mono"
                        >
                          <Phone className="h-3 w-3 text-amber-700" />
                          <span>{phone}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* ALL POSITIONS FOR 3RD & 4TH YEAR STUDENTS AT THIS COMPANY */}
            <div className="bg-white rounded border border-zinc-200 p-4 shadow-xs">
              <div className="flex items-center justify-between border-b border-zinc-100 pb-2 mb-2.5">
                <div className="flex items-center gap-1.5">
                  <Briefcase className="h-3.5 w-3.5 text-blue-600" />
                  <span className="text-xs font-bold text-zinc-900">
                    Open Roles for 3rd & 4th Year Students at {companyName || 'Company'}
                  </span>
                </div>
                {companyPositions.length > 0 && (
                  <span className="text-[10px] font-mono bg-blue-50 text-blue-700 border border-blue-200 px-1.5 py-0.2 rounded font-semibold">
                    {companyPositions.length} roles found
                  </span>
                )}
              </div>

              {isLoadingPositions ? (
                <div className="py-4 text-center text-xs text-zinc-400 flex items-center justify-center gap-2">
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                  <span>Loading student roles...</span>
                </div>
              ) : companyPositions.length > 0 ? (
                <div className="flex flex-col gap-2 max-h-72 overflow-y-auto pr-1">
                  {companyPositions.map((pos) => {
                    const isSelected = targetPosition === pos.title;
                    return (
                      <div
                        key={pos.id}
                        className={`p-2.5 rounded border text-xs transition-all flex flex-col gap-1.5 ${
                          isSelected
                            ? 'border-blue-500 bg-blue-50/60'
                            : 'border-zinc-200 hover:border-zinc-300 bg-zinc-50/50'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <span className="font-semibold text-zinc-900 block">{pos.title}</span>
                            <div className="flex flex-wrap items-center gap-1 text-[10px] text-zinc-500 mt-0.5">
                              <span className="rounded bg-emerald-50 text-emerald-800 border border-emerald-200 px-1 font-medium">
                                {pos.batch_eligibility}
                              </span>
                              <span>·</span>
                              <span className="flex items-center gap-0.5">
                                <MapPin className="h-2.5 w-2.5" />
                                {pos.location}
                              </span>
                              {pos.stipend_or_salary && (
                                <>
                                  <span>·</span>
                                  <span className="font-mono text-emerald-700 font-medium">
                                    {pos.stipend_or_salary}
                                  </span>
                                </>
                              )}
                            </div>
                          </div>

                          <div className="flex items-center gap-1 flex-shrink-0">
                            <button
                              type="button"
                              onClick={() => handleSelectPosition(pos)}
                              className={`px-2 py-0.5 rounded text-[10px] font-medium transition-colors ${
                                isSelected
                                  ? 'bg-blue-600 text-white'
                                  : 'bg-zinc-900 text-white hover:bg-zinc-800'
                              }`}
                            >
                              {isSelected ? 'Selected' : 'Target Role'}
                            </button>
                            <a
                              href={pos.apply_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-zinc-400 hover:text-zinc-700 p-0.5"
                              title="View job posting"
                            >
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="text-center py-4 text-xs text-zinc-400">
                  {companyName
                    ? `No open student roles indexed yet for "${companyName}". You can still type any position in the target field.`
                    : 'Search for a company to view all eligible 3rd/4th year internships and fresher roles.'}
                </div>
              )}
            </div>
          </div>

          {/* RIGHT COLUMN: Resume Upload & Pitch Designer (7 cols) */}
          <div className="lg:col-span-7 flex flex-col gap-4">
            <div className="bg-white rounded border border-zinc-200 p-4 shadow-xs flex flex-col gap-3.5">
              {/* CLEAR SENDER ID BANNER: Explains which ID it is sent from */}
              <div
                className={`p-3 rounded border text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 ${
                  settings.sender_email
                    ? 'bg-emerald-50/80 border-emerald-200 text-emerald-950'
                    : 'bg-amber-50 border-amber-300 text-amber-950'
                }`}
              >
                <div className="flex items-start sm:items-center gap-2.5">
                  <div className="p-1.5 rounded-full bg-white shadow-2xs">
                    <Mail className={`h-4 w-4 ${settings.sender_email ? 'text-emerald-700' : 'text-amber-700'}`} />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-semibold text-[11px] uppercase tracking-wider text-zinc-500">
                        Sending From:
                      </span>
                      {settings.sender_email ? (
                        <span className="font-mono font-bold text-zinc-900 bg-white px-2 py-0.5 rounded border border-emerald-300">
                          {settings.sender_name ? `${settings.sender_name} <${settings.sender_email}>` : settings.sender_email}
                        </span>
                      ) : (
                        <span className="font-semibold text-amber-800 bg-amber-100/70 px-2 py-0.5 rounded">
                          No Personal Email Configured Yet
                        </span>
                      )}
                    </div>
                    <p className="text-[10px] text-zinc-500 mt-0.5">
                      Sent directly from your own email account via authenticated SMTP. Recruiter replies will arrive directly in your personal inbox.
                    </p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => setIsSettingsOpen(true)}
                  className="flex-shrink-0 text-xs font-semibold px-2.5 py-1 rounded border border-zinc-300 bg-white hover:bg-zinc-50 text-zinc-800 shadow-2xs"
                >
                  {settings.sender_email ? 'Change Sender' : 'Set Up My Gmail'}
                </button>
              </div>

              {/* STEP 1: UPLOAD RESUME TO DESIGN PITCH */}
              <div className="border border-blue-200 rounded p-3 bg-blue-50/30">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-2">
                  <div className="flex items-center gap-1.5">
                    <Sparkles className="h-4 w-4 text-blue-600" />
                    <div>
                      <span className="text-xs font-bold text-zinc-900 block">
                        Auto-Design Pitch from Resume
                      </span>
                      <span className="text-[11px] text-zinc-500">
                        Upload your resume (PDF/DOCX) — we'll extract your skills, college & batch, and customize the cold email description automatically.
                      </span>
                    </div>
                  </div>

                  {resumeFile ? (
                    <div className="flex items-center gap-2 bg-white px-2.5 py-1 rounded border border-zinc-200 text-xs">
                      <FileText className="h-3.5 w-3.5 text-blue-600 flex-shrink-0" />
                      <span className="font-mono text-zinc-800 max-w-[140px] truncate">{resumeFile.name}</span>
                      <button
                        type="button"
                        onClick={() => {
                          setResumeFile(null);
                          setParsedProfile(null);
                        }}
                        className="text-zinc-400 hover:text-red-600"
                        title="Remove resume"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ) : (
                    <label className="cursor-pointer bg-zinc-900 hover:bg-zinc-800 text-white rounded px-3 py-1.5 text-xs font-medium flex items-center gap-1.5 shadow-2xs flex-shrink-0">
                      <Upload className="h-3.5 w-3.5" />
                      <span>{isParsingResume ? 'Parsing...' : 'Upload Resume'}</span>
                      <input
                        type="file"
                        accept=".pdf,.doc,.docx,.txt"
                        className="hidden"
                        onChange={(e) => {
                          if (e.target.files && e.target.files[0]) {
                            handleResumeUpload(e.target.files[0]);
                          }
                        }}
                      />
                    </label>
                  )}
                </div>

                {/* Extracted Profile Chips if parsed */}
                {parsedProfile && (
                  <div className="mt-2 pt-2 border-t border-blue-100 flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span className="font-semibold text-zinc-600">Extracted:</span>
                    {parsedProfile.name && (
                      <span className="bg-white border border-blue-200 px-1.5 py-0.5 rounded font-medium text-zinc-800">
                        Name: {parsedProfile.name}
                      </span>
                    )}
                    {parsedProfile.college && (
                      <span className="bg-white border border-blue-200 px-1.5 py-0.5 rounded font-medium text-zinc-800">
                        College: {parsedProfile.college}
                      </span>
                    )}
                    {parsedProfile.batch_year && (
                      <span className="bg-white border border-blue-200 px-1.5 py-0.5 rounded font-medium text-zinc-800">
                        Batch: {parsedProfile.batch_year}
                      </span>
                    )}
                    {parsedProfile.key_skills.slice(0, 5).map((sk) => (
                      <span key={sk} className="bg-blue-100/60 text-blue-800 px-1.5 py-0.5 rounded font-mono text-[10px]">
                        {sk}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              {/* STEP 2: COMPOSE COLD OUTREACH FORM */}
              <form onSubmit={handleSendEmail} className="flex flex-col gap-3">
                {/* SELECT OPEN POSITION DIRECTLY FROM RIGHT FIELD */}
                {companyPositions.length > 0 && (
                  <div className="p-3 bg-zinc-50 border border-zinc-200 rounded-md">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-[11px] font-bold text-zinc-900 uppercase tracking-wider flex items-center gap-1.5">
                        <Briefcase className="h-3.5 w-3.5 text-blue-600" />
                        Select Open Position at {companyName || 'Company'}:
                      </span>
                      <span className="text-[10px] text-zinc-500">
                        Clicking an open role crafts pitch from its JD + your resume
                      </span>
                    </div>

                    <div className="flex flex-wrap gap-1.5 max-h-36 overflow-y-auto pr-1">
                      {companyPositions.map((pos) => {
                        const isSelected = selectedPositionObj?.id === pos.id || targetPosition === pos.title;
                        return (
                          <button
                            key={pos.id}
                            type="button"
                            onClick={() => handleSelectPosition(pos)}
                            className={`text-left px-2.5 py-1.5 rounded border text-xs transition-all flex items-center gap-2 ${
                              isSelected
                                ? 'bg-blue-600 text-white border-blue-600 shadow-xs'
                                : 'bg-white hover:bg-zinc-100 text-zinc-800 border-zinc-300'
                            }`}
                          >
                            <span className="font-semibold">{pos.title}</span>
                            {pos.stipend_or_salary && (
                              <span
                                className={`text-[10px] font-mono px-1 py-0.2 rounded font-medium ${
                                  isSelected ? 'bg-blue-500 text-white' : 'bg-emerald-50 text-emerald-800'
                                }`}
                              >
                                {pos.stipend_or_salary}
                              </span>
                            )}
                            {isSelected && <Check className="h-3 w-3 ml-auto text-white flex-shrink-0" />}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* JD PITCH TAILORING STATUS / BADGE */}
                {isCraftingJdPitch && (
                  <div className="p-2.5 bg-blue-50 border border-blue-200 rounded text-xs flex items-center gap-2 text-blue-900 animate-pulse">
                    <RefreshCw className="h-3.5 w-3.5 animate-spin text-blue-600" />
                    <span>Analyzing Job Description & your resume skills to craft a tailored application...</span>
                  </div>
                )}

                {pitchCraftedSuccess && !isCraftingJdPitch && (
                  <div className="p-2.5 bg-emerald-50/90 border border-emerald-300 rounded text-xs flex flex-col gap-1.5">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-emerald-950 flex items-center gap-1.5">
                        <Sparkles className="h-3.5 w-3.5 text-emerald-600" />
                        Application Crafted from JD & Resume for &ldquo;{pitchCraftedSuccess.position}&rdquo;
                      </span>
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-900 font-semibold">
                        {pitchCraftedSuccess.source === 'gemini_1.5_flash' ? 'Gemini AI 1.5 Flash' : 'Smart JD Matcher'}
                      </span>
                    </div>
                    {pitchCraftedSuccess.matchedSkills && pitchCraftedSuccess.matchedSkills.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1 text-[10px] text-emerald-800">
                        <span className="font-semibold">Matched JD Tech Stack:</span>
                        {pitchCraftedSuccess.matchedSkills.map((sk) => (
                          <span key={sk} className="bg-white border border-emerald-200 px-1.5 py-0.2 rounded font-mono">
                            {sk}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {/* Row 1: Target Position & Company */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="text-[11px] font-semibold text-zinc-700 flex items-center gap-1">
                        <Briefcase className="h-3 w-3 text-blue-600" />
                        Target Position at {companyName || 'Company'}
                      </label>
                      {companyPositions.length > 0 && (
                        <span className="text-[10px] text-blue-700 bg-blue-50 border border-blue-200 px-1.5 py-0.2 rounded font-semibold">
                          {companyPositions.length} open roles
                        </span>
                      )}
                    </div>

                    {companyPositions.length > 0 ? (
                      <div className="flex flex-col gap-1.5">
                        <div className="relative">
                          <select
                            value={isCustomRole ? 'custom_role' : (selectedPositionObj ? String(selectedPositionObj.id) : targetPosition)}
                            onChange={(e) => {
                              const val = e.target.value;
                              if (val === 'custom_role') {
                                setIsCustomRole(true);
                                setSelectedPositionObj(null);
                              } else {
                                setIsCustomRole(false);
                                const found = companyPositions.find((p) => String(p.id) === val || p.title === val);
                                if (found) {
                                  handleSelectPosition(found);
                                } else {
                                  setTargetPosition(val);
                                  setSelectedPositionObj(null);
                                  triggerJdAndResumePitch(null, recipientName, companyName);
                                }
                              }
                            }}
                            className="w-full h-8 pl-2.5 pr-7 text-xs rounded border border-blue-300 focus:outline-none focus:border-blue-500 font-semibold bg-blue-50/50 text-zinc-900 cursor-pointer appearance-none truncate"
                          >
                            <option value="" disabled>-- Select Open Position at {companyName} --</option>
                            {companyPositions.map((pos) => (
                              <option key={pos.id} value={String(pos.id)}>
                                {pos.title} {pos.stipend_or_salary ? `• ${pos.stipend_or_salary}` : ''} • {pos.batch_eligibility}
                              </option>
                            ))}
                            <option value="custom_role">Type another custom position...</option>
                          </select>
                          <ChevronDown className="h-3.5 w-3.5 text-zinc-500 absolute right-2 top-2.5 pointer-events-none" />
                        </div>

                        {isCustomRole && (
                          <input
                            type="text"
                            required
                            placeholder="Type custom position (e.g. SDE-1, Data Analyst Intern)"
                            value={targetPosition}
                            onChange={(e) => {
                              setTargetPosition(e.target.value);
                              const currTpl = templates.find((t) => t.id === selectedTemplateId) || templates[0];
                              if (currTpl) applyTemplate(currTpl, recipientName, companyName, e.target.value);
                            }}
                            className="w-full h-8 px-2.5 text-xs rounded border border-zinc-200 focus:outline-none focus:border-zinc-400 font-medium bg-zinc-50/50"
                          />
                        )}
                      </div>
                    ) : (
                      <input
                        type="text"
                        required
                        placeholder="e.g. Backend Engineering Intern or SDE-1"
                        value={targetPosition}
                        onChange={(e) => {
                          setTargetPosition(e.target.value);
                          const currTpl = templates.find((t) => t.id === selectedTemplateId) || templates[0];
                          if (currTpl) applyTemplate(currTpl, recipientName, companyName, e.target.value);
                        }}
                        className="w-full h-8 px-2.5 text-xs rounded border border-zinc-200 focus:outline-none focus:border-zinc-400 font-medium bg-zinc-50/50"
                      />
                    )}
                  </div>

                  <div>
                    <label className="block text-[11px] font-semibold text-zinc-600 mb-1">
                      Recipient Work Email
                    </label>
                    <input
                      type="email"
                      required
                      placeholder="e.g. priya.sharma@meesho.com"
                      value={recipientEmail}
                      onChange={(e) => setRecipientEmail(e.target.value)}
                      className="w-full h-8 px-2.5 text-xs rounded border border-zinc-200 focus:outline-none focus:border-zinc-400 font-mono bg-zinc-50/50"
                    />
                  </div>
                </div>

                {/* Subject Line */}
                <div>
                  <label className="block text-[11px] font-semibold text-zinc-600 mb-1">
                    Subject Line
                  </label>
                  <input
                    type="text"
                    required
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    className="w-full h-8 px-2.5 text-xs rounded border border-zinc-200 focus:outline-none focus:border-zinc-400 font-medium"
                  />
                </div>

                {/* TARGET POSITION & DISPATCH IDENTITY STRIP */}
                <div className="bg-zinc-50 border border-zinc-200 rounded p-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-semibold text-zinc-500 text-[11px] uppercase tracking-wider">Position:</span>
                    <span className="font-semibold text-blue-900 bg-blue-50 border border-blue-200 px-2 py-0.5 rounded shadow-2xs font-mono text-[11px]">
                      {targetPosition || 'Software Engineering Intern'}
                    </span>
                    {companyName && (
                      <span className="text-zinc-600 font-medium">at <strong className="text-zinc-900">{companyName}</strong></span>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span className="text-zinc-500 font-medium">Sending From:</span>
                    {settings.sender_email ? (
                      <span className="font-mono font-bold text-emerald-800 bg-emerald-100/70 border border-emerald-300 px-2 py-0.5 rounded" title="This mail will be dispatched from your personal authenticated address">
                        {settings.sender_name ? `${settings.sender_name} (${settings.sender_email})` : settings.sender_email}
                      </span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setIsSettingsOpen(true)}
                        className="text-amber-900 bg-amber-100 hover:bg-amber-200 border border-amber-300 px-2 py-0.5 rounded font-semibold underline"
                      >
                        Set Your Email ID
                      </button>
                    )}
                  </div>
                </div>

                {/* Email Body & Description */}
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                    <label className="block text-[11px] font-semibold text-zinc-600">
                      Cold Email Pitch & Description
                    </label>
                    <div className="flex items-center gap-2 text-[11px] text-zinc-500">
                      {resumeFile && (
                        <button
                          type="button"
                          onClick={() => handleResumeUpload(resumeFile)}
                          disabled={isParsingResume}
                          className="text-[11px] text-blue-700 bg-blue-50 hover:bg-blue-100 border border-blue-200 px-2 py-0.5 rounded font-medium flex items-center gap-1"
                          title="Re-run AI pitch generation using your uploaded resume for the current position"
                        >
                          <Sparkles className="h-3 w-3 text-blue-600" />
                          <span>Re-craft from Resume</span>
                        </button>
                      )}
                    </div>
                  </div>
                  <textarea
                    rows={11}
                    required
                    value={bodyText}
                    onChange={(e) => setBodyText(e.target.value)}
                    className="w-full p-2.5 text-xs font-mono rounded border border-zinc-200 focus:outline-none focus:border-zinc-400 leading-relaxed bg-zinc-50/30"
                  />
                </div>

                {/* Feedback banner */}
                {sendStatus && (
                  <div
                    className={`p-2.5 rounded border text-xs flex items-center gap-2 ${
                      sendStatus.type === 'success'
                        ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                        : 'bg-red-50 border-red-200 text-red-800'
                    }`}
                  >
                    {sendStatus.type === 'success' ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-600 flex-shrink-0" />
                    ) : (
                      <AlertCircle className="h-4 w-4 text-red-600 flex-shrink-0" />
                    )}
                    <span>{sendStatus.message}</span>
                  </div>
                )}

                {/* ACTION BAR */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-1 border-t border-zinc-100">
                  <div className="text-[11px] text-zinc-500">
                    Will send from: <span className="font-mono text-zinc-800 font-semibold">{settings.sender_email || 'Not configured'}</span>
                  </div>

                  <div className="flex items-center gap-2">
                    {/* 1-Click Open in Gmail Web / Mail App */}
                    <a
                      href={`mailto:${recipientEmail}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(bodyText)}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="h-9 px-3 rounded border border-zinc-200 bg-white hover:bg-zinc-50 font-medium text-xs text-zinc-700 flex items-center gap-1.5 transition-colors shadow-2xs"
                      title="Open in your default email client (Gmail / Outlook) with pre-filled pitch"
                    >
                      <ExternalLink className="h-3.5 w-3.5 text-zinc-500" />
                      <span>Open in Gmail App</span>
                    </a>

                    {/* Direct SMTP Dispatch with Resume Attachment */}
                    <button
                      type="submit"
                      disabled={isSending}
                      className="h-9 px-5 bg-zinc-900 text-white hover:bg-zinc-800 rounded font-medium text-xs flex items-center gap-2 transition-colors disabled:opacity-50 shadow-xs"
                    >
                      {isSending ? (
                        <>
                          <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                          <span>Dispatching Email & Resume...</span>
                        </>
                      ) : (
                        <>
                          <Send className="h-3.5 w-3.5" />
                          <span>Send Pitch & Resume</span>
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </form>
            </div>
          </div>
        </div>
      ) : (
        /* HISTORY TAB */
        <div className="bg-white rounded border border-zinc-200 p-4 shadow-xs">
          <h2 className="text-xs font-semibold text-zinc-900 uppercase tracking-wider mb-3 flex items-center gap-1.5">
            <Clock className="h-3.5 w-3.5 text-zinc-500" />
            Sent Outreach History
          </h2>

          {history.length === 0 ? (
            <div className="text-center py-8 text-zinc-400 text-xs">
              No emails sent yet. Once you send pitches to recruiters, they will appear here with delivery timestamps.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-zinc-200 bg-zinc-50 text-[11px] font-semibold text-zinc-500 uppercase">
                    <th className="py-2 px-3">Recipient</th>
                    <th className="py-2 px-3">Company</th>
                    <th className="py-2 px-3">Subject</th>
                    <th className="py-2 px-3">Resume</th>
                    <th className="py-2 px-3">Status</th>
                    <th className="py-2 px-3 text-right">Time</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-100">
                  {history.map((item) => (
                    <tr key={item.id} className="hover:bg-zinc-50">
                      <td className="py-2.5 px-3">
                        <div className="font-medium text-zinc-900">{item.recipient_name || item.recipient_email}</div>
                        <div className="font-mono text-[10px] text-zinc-400">{item.recipient_email}</div>
                      </td>
                      <td className="py-2.5 px-3 font-medium text-zinc-700">{item.company || '—'}</td>
                      <td className="py-2.5 px-3 text-zinc-600 max-w-xs truncate">{item.subject}</td>
                      <td className="py-2.5 px-3">
                        {item.has_attachment ? (
                          <span className="inline-flex items-center gap-1 text-[11px] text-emerald-700 bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-200">
                            <Paperclip className="h-3 w-3" />
                            <span>Attached</span>
                          </span>
                        ) : (
                          <span className="text-zinc-400 font-mono text-[10px]">—</span>
                        )}
                      </td>
                      <td className="py-2.5 px-3">
                        <span
                          className={`inline-block px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase ${
                            item.status === 'sent'
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-red-100 text-red-800'
                          }`}
                        >
                          {item.status}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono text-[11px] text-zinc-400">
                        {new Date(item.sent_at).toLocaleDateString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* SMTP EMAIL SETTINGS MODAL */}
      {isSettingsOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-lg border border-zinc-200 shadow-xl max-w-lg w-full flex flex-col max-h-[88vh]">
            <div className="flex items-center justify-between border-b border-zinc-100 px-5 py-3 shrink-0">
              <div className="flex items-center gap-1.5 font-bold text-sm text-zinc-900">
                <Settings className="h-4 w-4 text-zinc-600" />
                <span>Outreach Sender Email Configuration</span>
              </div>
              <button onClick={() => setIsSettingsOpen(false)} className="text-zinc-400 hover:text-zinc-600 p-1 rounded hover:bg-zinc-100">
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="p-5 overflow-y-auto flex flex-col gap-3">

            <p className="text-xs text-zinc-500">
              Emails will be dispatched directly from your own email account via authenticated SMTP. Recruiter replies will go straight to your inbox.
            </p>

            {/* Quick Gmail Instructions */}
            <div className="p-2.5 bg-blue-50/70 border border-blue-200 rounded text-[11px] text-blue-900 leading-relaxed">
              <span className="font-semibold block mb-0.5">Using Gmail?</span>
              Use your Gmail address with a free 16-character <strong>App Password</strong> (Google Account → Security → 2-Step Verification → App Passwords).
            </div>

            <div className="flex flex-col gap-2.5 text-xs">
              <div>
                <label className="block text-[11px] font-semibold text-zinc-600 mb-0.5">Your Full Name</label>
                <input
                  type="text"
                  placeholder="e.g. Apoorv Sharma"
                  value={settings.sender_name}
                  onChange={(e) => setSettings({ ...settings, sender_name: e.target.value })}
                  className="w-full h-8 px-2.5 rounded border border-zinc-200 bg-zinc-50/50"
                />
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-zinc-600 mb-0.5">Your Email Address (Sender ID)</label>
                <input
                  type="email"
                  placeholder="e.g. yourname@gmail.com"
                  value={settings.sender_email}
                  onChange={(e) => setSettings({ ...settings, sender_email: e.target.value, smtp_user: e.target.value })}
                  className="w-full h-8 px-2.5 rounded border border-zinc-200 font-mono bg-zinc-50/50"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-semibold text-zinc-600 mb-0.5">SMTP Server Host</label>
                  <input
                    type="text"
                    value={settings.smtp_host}
                    onChange={(e) => setSettings({ ...settings, smtp_host: e.target.value })}
                    className="w-full h-8 px-2 rounded border border-zinc-200 font-mono text-[11px]"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-zinc-600 mb-0.5">Port (587 or 465)</label>
                  <input
                    type="number"
                    value={settings.smtp_port}
                    onChange={(e) => setSettings({ ...settings, smtp_port: parseInt(e.target.value) || 587 })}
                    className="w-full h-8 px-2 rounded border border-zinc-200 font-mono text-[11px]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-zinc-600 mb-0.5">Google App Password (16 characters)</label>
                <input
                  type="password"
                  placeholder="16-character Google App Password"
                  value={settings.smtp_password}
                  onChange={(e) => setSettings({ ...settings, smtp_password: e.target.value })}
                  className="w-full h-8 px-2.5 rounded border border-zinc-200 font-mono bg-zinc-50/50"
                />
              </div>
            </div>

            {/* OPTIONAL FREE API KEYS SECTION */}
            <div className="border-t border-zinc-200 pt-2.5 mt-1">
              <div className="flex items-center justify-between mb-1">
                <span className="text-[11px] font-bold text-zinc-900 uppercase tracking-wider flex items-center gap-1">
                  <Sparkles className="h-3 w-3 text-emerald-600" />
                  Free Recruiter Discovery API Keys (Optional)
                </span>
                <span className="text-[10px] text-zinc-400">100% Free Tiers</span>
              </div>
              <p className="text-[10px] text-zinc-500 mb-2 leading-relaxed">
                Add free keys to automatically pull live recruiter names and emails for any company. If left blank, the app uses its verified talent pool and Google links.
              </p>

              <div className="flex flex-col gap-2 text-xs">
                <div>
                  <div className="flex items-center justify-between mb-0.5">
                    <label className="text-[11px] font-semibold text-zinc-700">Hunter.io API Key</label>
                    <a
                      href="https://hunter.io"
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-[10px] text-emerald-600 hover:underline"
                    >
                      Get Free Key (25/mo free) ↗
                    </a>
                  </div>
                  <input
                    type="password"
                    placeholder="e.g. 5a1b2c3d4e5f6g7h8i9j"
                    value={settings.hunter_api_key || ''}
                    onChange={(e) => setSettings({ ...settings, hunter_api_key: e.target.value })}
                    className="w-full h-8 px-2.5 rounded border border-zinc-200 font-mono text-[11px] bg-zinc-50/50"
                  />
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <div className="flex items-center justify-between mb-0.5">
                      <label className="text-[11px] font-semibold text-zinc-700">Google CSE Key</label>
                      <a
                        href="https://programmablesearchengine.google.com"
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-[10px] text-blue-600 hover:underline"
                      >
                        Free 100/day ↗
                      </a>
                    </div>
                    <input
                      type="password"
                      placeholder="AIzaSy..."
                      value={settings.google_cse_api_key || ''}
                      onChange={(e) => setSettings({ ...settings, google_cse_api_key: e.target.value })}
                      className="w-full h-8 px-2 rounded border border-zinc-200 font-mono text-[11px] bg-zinc-50/50"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-semibold text-zinc-700 mb-0.5">Google Engine ID (CX)</label>
                    <input
                      type="text"
                      placeholder="e.g. 017576662..."
                      value={settings.google_cse_cx || ''}
                      onChange={(e) => setSettings({ ...settings, google_cse_cx: e.target.value })}
                      className="w-full h-8 px-2 rounded border border-zinc-200 font-mono text-[11px] bg-zinc-50/50"
                    />
                  </div>
                </div>

                <div>
                  <div className="flex items-center justify-between mb-0.5">
                    <label className="text-[11px] font-semibold text-zinc-700">Google Gemini API Key (Optional AI Pitch Tailoring)</label>
                    <a
                      href="https://aistudio.google.com/app/apikey"
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-[10px] text-purple-600 font-semibold hover:underline"
                    >
                      Free Google AI Studio Key (1,500/day free) ↗
                    </a>
                  </div>
                  <input
                    type="password"
                    placeholder="AIzaSy... (Gemini 1.5 Flash)"
                    value={settings.gemini_api_key || ''}
                    onChange={(e) => setSettings({ ...settings, gemini_api_key: e.target.value })}
                    className="w-full h-8 px-2.5 rounded border border-purple-200 font-mono text-[11px] bg-purple-50/20"
                  />
                  <span className="text-[10px] text-zinc-400 mt-0.5 block">
                    Zero credit card needed. If left empty, jobHunT uses its algorithmic Smart JD Matcher.
                  </span>
                </div>

                <div>
                  <div className="flex items-center justify-between mb-0.5">
                    <label className="text-[11px] font-semibold text-zinc-700">SerpApi Key (Optional)</label>
                    <a
                      href="https://serpapi.com"
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-[10px] text-zinc-500 hover:underline"
                    >
                      Free 100/mo ↗
                    </a>
                  </div>
                  <input
                    type="password"
                    placeholder="SerpApi secret key"
                    value={settings.serpapi_key || ''}
                    onChange={(e) => setSettings({ ...settings, serpapi_key: e.target.value })}
                    className="w-full h-8 px-2.5 rounded border border-zinc-200 font-mono text-[11px] bg-zinc-50/50"
                  />
                </div>
              </div>
            </div>

            {smtpFeedback && (
              <div
                className={`p-2 rounded text-[11px] border ${
                  smtpFeedback.type === 'success'
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                    : 'bg-red-50 border-red-200 text-red-800'
                }`}
              >
                {smtpFeedback.message}
              </div>
            )}

            </div>

            {/* Pinned Sticky Footer - Always Visible */}
            <div className="flex items-center justify-between border-t border-zinc-100 px-5 py-3 shrink-0 bg-zinc-50 rounded-b-lg">
              <button
                type="button"
                onClick={handleTestSmtp}
                disabled={isTestingSmtp}
                className="text-xs font-medium text-zinc-700 hover:text-zinc-900 border border-zinc-200 bg-white hover:bg-zinc-50 rounded px-3 py-1.5 transition-colors"
              >
                {isTestingSmtp ? 'Testing...' : 'Test Connection'}
              </button>

              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setIsSettingsOpen(false)}
                  className="text-xs font-medium text-zinc-600 hover:text-zinc-900 px-3 py-1.5 rounded hover:bg-zinc-200/60 transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleSaveSettings}
                  className="text-xs font-semibold text-white bg-zinc-900 hover:bg-zinc-800 px-4 py-1.5 rounded transition-colors shadow-xs"
                >
                  Save Settings
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
