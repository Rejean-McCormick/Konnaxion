// frontend/app/teambuilder/page.tsx
'use client';

import { useLanguage } from '@/context/LanguageContext';
import { format } from 'date-fns'; // You might need to install date-fns: npm install date-fns
import Link from 'next/link';
import React, { useEffect, useState } from 'react';

import { teambuilderService } from '@/services/teambuilder';
import { IBuilderSession } from '@/services/teambuilder/types';


export default function TeamBuilderDashboard() {
  const { t: i18nT } = useLanguage();
  const [sessions, setSessions] = useState<IBuilderSession[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchSessions = async () => {
      try {
        const data = await teambuilderService.getSessions();
        setSessions(data);
      } catch (err) {
        setError(i18nT("ui.teambuilder.failedToLoadSessionsPleaseTryAgain"));
        console.error(err);
      } finally {
        setLoading(false);
      }
    };

    fetchSessions();
  }, [i18nT]);

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-primary"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-card border border-destructive text-destructive px-4 py-3 rounded relative" role="alert">
        <strong className="font-bold">{i18nT("ui.teambuilder.error")} </strong>
        <span className="block sm:inline">{error}</span>
      </div>
    );
  }

  return (
    <div>
      <div className="flex flex-col gap-4 sm:flex-row sm:justify-between sm:items-end mb-6">
        <div>
          <h1 className="text-3xl font-bold text-foreground">{i18nT("ui.teambuilder.teamBuilderSessions")}</h1>
          <p className="text-muted-foreground mt-1">
            {i18nT("ui.teambuilder.manageYourTeamGenerationHistoryAndCreate")}
          </p>
        </div>
        {/* The "New Session" button is already in the layout, but having a prominent one here is good UX too */}
        <Link href="/teambuilder/create" className="bg-primary text-primary-foreground px-6 py-3 rounded-lg font-semibold shadow-md hover:opacity-90 transition-all inline-flex items-center gap-2 self-start focus-visible:outline focus-visible:outline-2 focus-visible:outline-ring">
             <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
               <path fillRule="evenodd" d="M10 3a1 1 0 011 1v5h5a1 1 0 110 2h-5v5a1 1 0 11-2 0v-5H4a1 1 0 110-2h5V4a1 1 0 011-1z" clipRule="evenodd" />
             </svg>
             {i18nT("ui.teambuilder.startNewSession")}
        </Link>
      </div>

      {sessions.length === 0 ? (
        <div className="text-center px-4 py-16 bg-card text-card-foreground rounded-xl border-2 border-dashed border-border">
          <svg xmlns="http://www.w3.org/2000/svg" className="h-16 w-16 mx-auto text-muted-foreground mb-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
          </svg>
          <h3 className="text-lg font-medium text-foreground">{i18nT("ui.teambuilder.noSessionsYet")}</h3>
          <p className="text-muted-foreground mt-1 mb-6 max-w-sm mx-auto">
            {i18nT("ui.teambuilder.getStartedByCreatingANewSession")}
          </p>
        </div>
      ) : (
        <div className="grid min-w-0 gap-6 md:grid-cols-2 lg:grid-cols-3">
          {sessions.map((session) => (
            <Link key={session.id} href={`/teambuilder/${session.id}`}>
              <div className="group bg-card text-card-foreground border border-border rounded-xl p-4 sm:p-6 hover:shadow-lg transition-shadow cursor-pointer h-full flex flex-col">
                <div className="flex flex-wrap gap-2 justify-between items-start mb-2">
                  <h2 className="min-w-0 break-words text-xl font-bold text-card-foreground group-hover:text-[var(--koa-focus)] transition-colors">
                    {session.name}
                  </h2>
                  <span className={`px-2 py-1 text-xs font-semibold rounded-full 
                    ${session.status === 'COMPLETED' ? 'bg-green-100 text-green-800' : 
                      session.status === 'PROCESSING' ? 'bg-blue-100 text-blue-800' : 
                      'bg-muted text-muted-foreground'}`}>
                    {session.status}
                  </span>
                </div>
                
                <p className="text-sm text-muted-foreground mb-4 line-clamp-2 flex-1">
                  {session.description || i18nT("ui.teambuilder.noDescriptionProvided")}
                </p>
                
                <div className="border-t border-border pt-4 mt-2 space-y-2">
                   <div className="flex justify-between text-sm">
                     <span className="text-muted-foreground">{i18nT("ui.teambuilder.candidates")}</span>
                     <span className="font-medium">{session.candidates_count}</span>
                   </div>
                   <div className="flex justify-between text-sm">
                     <span className="text-muted-foreground">{i18nT("ui.teambuilder.teamsCreated")}</span>
                     <span className="font-medium">{session.teams?.length || 0}</span>
                   </div>
                   <div className="flex justify-between text-sm">
                     <span className="text-muted-foreground">{i18nT("ui.teambuilder.date")}</span>
                     <span className="font-medium">
                       {session.created_at ? format(new Date(session.created_at), 'MMM d, yyyy') : '-'}
                     </span>
                   </div>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}