import React, { useState, useEffect } from 'react';
import { checkAlertsLock } from '../../api';

export const AlertsNotificationsView: React.FC = () => {
  const [lockInfo, setLockInfo] = useState<{
    locked: boolean;
    reasonCode: string | null;
    message: string | null;
  }>({
    locked: true,
    reasonCode: 'ACCESS_CONTROL_NOT_CONFIGURED',
    message: 'Access control not configured for operational alert dispatches.',
  });

  const [activeLang, setActiveLang] = useState<'EN' | 'HI' | 'AS' | 'BN' | 'NE'>('EN');

  useEffect(() => {
    checkAlertsLock().then((res) => {
      if (res.statusCode === 403) {
        setLockInfo({
          locked: true,
          reasonCode: res.reasonCode || 'ACCESS_CONTROL_NOT_CONFIGURED',
          message: res.message || 'Operational warning dispatches are locked by security policy.',
        });
      }
    });
  }, []);

  const alertBulletins = {
    EN: {
      title: 'ORANGE ADVISORY: NH-29 Pagla Pahar Cut-Slope Vulnerability',
      body: 'Excessive antecedent precipitation has elevated pore water pressures along NH-29 Km 14.2. Slope failure likelihood is high under continuing downpours. Essential lifeline traffic regulated by Border Roads Organisation.',
      action: 'Avoid non-essential nighttime travel along Chumukedima corridor.',
    },
    HI: {
      title: 'नारंगी चेतावनी: राष्ट्रीय राजमार्ग-29 पगला पहाड़ भूस्खलन संवेदनशीलता',
      body: 'अत्यधिक वर्षा के कारण एनएच-29 किमी 14.2 पर भूस्खलन की संभावना बढ़ गई है। सीमा सड़क संगठन द्वारा यातायात नियंत्रित किया जा रहा है।',
      action: 'चुमुकेदिमा मार्ग पर रात में गैर-जरूरी यात्रा से बचें।',
    },
    AS: {
      title: 'কমলা সতৰ্কবাণী: ৰাষ্ট্ৰীয় ঘাইপথ-২৯ পাগলা পাহাৰ ভূমিস্খলনৰ সম্ভাৱনা',
      body: 'অত্যাধিক বৰষুণৰ ফলত এন এইচ-২৯ ত ভূমিস্খলনৰ আশংকা বৃদ্ধি পাইছে। সীমান্ত পথ সংস্থাই যান-বাহন চলাচল নিয়ন্ত্ৰণ কৰিছে।',
      action: 'ৰাতিৰ সময়ত এই পথত অপ্ৰয়োজনীয় যাত্ৰা পৰিহাৰ কৰক।',
    },
    BN: {
      title: 'কমলা সতর্কতা: জাতীয় সড়ক-২৯ পাগলা পাহাড় ভূমিধস ঝুঁকি',
      body: 'ভারী বৃষ্টির কারণে এনএইচ-২৯ কিলোমিটার ১৪.২-এ ভূমিধসের আশঙ্কা প্রবল। সীমান্ত সড়ক সংস্থা যানবাহন চলাচল নিয়ন্ত্রণ করছে।',
      action: 'অপ্রয়োজনীয় রাতের ভ্রমণ এড়িয়ে চলুন।',
    },
    NE: {
      title: 'सुन्तला सचेतना: राष्ट्रिय राजमार्ग-२९ पगला पहार पहिरो जोखिम',
      body: 'भारी वर्षाका कारण एनएच-२९ मा पहिरोको उच्च जोखिम छ। सीमा सडक संगठनले यातायात नियन्त्रण गरिरहेको छ।',
      action: 'अति आवश्यक बाहेक रातिको समयमा यात्रा नगर्नुहोस्।',
    },
  };

  const currentBulletin = alertBulletins[activeLang];

  return (
    <div className="flex flex-col gap-space-md w-full">
      {/* Top Banner */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col md:flex-row md:items-center justify-between gap-space-sm">
        <div className="flex items-center gap-space-sm">
          <div className="w-12 h-12 rounded-xl bg-primary-container text-white flex items-center justify-center shadow">
            <span className="material-symbols-outlined text-[28px] text-amber-500">warning</span>
          </div>
          <div>
            <div className="flex items-center gap-space-xs font-label-telemetry-micro text-[10px] text-amber-700 uppercase font-bold tracking-wider">
              <span>DISASTER MANAGEMENT ACT 2005 SECTION 30(2)</span>
              <span>·</span>
              <span>DRAFT RESEARCH ONLY</span>
            </div>
            <h2 className="font-headline-sm text-lg md:text-xl font-bold text-primary">
              Early Warning Management & Multilingual Notification Engine
            </h2>
            <p className="font-body-sm text-xs text-on-surface-variant">
              Common Alerting Protocol (CAP v1.2) XML formatting, cell broadcast drafting & role-gated dispatch authorization.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="px-2.5 py-1 rounded bg-amber-100 text-amber-900 border border-amber-300 font-semibold text-xs flex items-center gap-1.5">
            <span className="material-symbols-outlined text-[15px]">lock</span>
            <span>DISPATCH LOCK: ACTIVE</span>
          </span>
        </div>
      </div>

      {/* Mandatory Operational Security Lock Callout (403 ACCESS_CONTROL_NOT_CONFIGURED) */}
      <div className="w-full rounded-xl p-space-md bg-amber-50 border-2 border-amber-400 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-space-md">
        <div className="flex items-start gap-space-sm">
          <div className="w-10 h-10 rounded-lg bg-amber-200 text-amber-900 flex items-center justify-center shrink-0 mt-0.5">
            <span className="material-symbols-outlined text-[22px]">gavel</span>
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-bold text-amber-950 text-sm">
                Operational Warning Issuance Disabled
              </span>
              <span className="px-2 py-0.5 rounded bg-amber-200 text-amber-950 font-mono text-[10px] font-bold">
                HTTP 403 {lockInfo.reasonCode || 'ACCESS_CONTROL_NOT_CONFIGURED'}
              </span>
            </div>
            <p className="text-xs text-amber-900 mt-1">
              Authorized Dispatch Level: District Magistrate / State Disaster Management Authority (SDMA) sign-off required prior to cell broadcast. Operational alert dissemination routes are strictly locked pending security key configuration.
            </p>
          </div>
        </div>

        <div className="shrink-0 flex items-center gap-2">
          <button
            type="button"
            disabled
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-outline-variant/40 text-on-surface-variant/70 font-semibold text-xs cursor-not-allowed border border-outline-variant/60"
            title="Locked pending access control configuration"
          >
            <span className="material-symbols-outlined text-[16px]">lock</span>
            <span>Live Broadcast Locked</span>
          </button>
        </div>
      </div>

      {/* Multilingual Advisory Bulletin Drafts */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col gap-space-md">
        <div className="flex flex-wrap items-center justify-between pb-space-xs border-b border-outline-variant/20 gap-2">
          <div className="font-bold text-sm text-primary flex items-center gap-2">
            <span className="material-symbols-outlined text-[18px] text-secondary">translate</span>
            <span>CAP-Compliant Multilingual Draft Review</span>
          </div>

          {/* Language selector */}
          <div className="flex items-center gap-1 bg-surface-container p-1 rounded-lg text-xs font-semibold">
            {(['EN', 'HI', 'AS', 'BN', 'NE'] as const).map((lang) => (
              <button
                key={lang}
                type="button"
                onClick={() => setActiveLang(lang)}
                className={`px-2.5 py-1 rounded transition-all ${
                  activeLang === lang ? 'bg-primary-container text-white shadow-sm' : 'text-on-surface hover:text-primary'
                }`}
              >
                {lang === 'EN' && 'English'}
                {lang === 'HI' && 'हिन्दी'}
                {lang === 'AS' && 'অসমীয়া'}
                {lang === 'BN' && 'বাংলা'}
                {lang === 'NE' && 'नेपाली'}
              </button>
            ))}
          </div>
        </div>

        {/* Bulletin Preview Card */}
        <div className="p-space-md rounded-xl bg-surface-container-low border border-outline-variant/30 flex flex-col gap-space-sm">
          <div className="flex items-center justify-between pb-2 border-b border-outline-variant/20">
            <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-900 border border-amber-300 font-bold text-xs">
              ADVISORY DRAFT (RESEARCH ONLY)
            </span>
            <span className="font-mono text-[11px] text-on-surface-variant">
              Format: CAP v1.2 XML / JSON-LD
            </span>
          </div>

          <h3 className="text-base font-bold text-primary">{currentBulletin.title}</h3>
          <p className="text-xs text-on-surface leading-relaxed">{currentBulletin.body}</p>

          <div className="p-space-sm rounded-lg bg-surface-container text-xs text-secondary font-semibold flex items-center gap-2">
            <span className="material-symbols-outlined text-[16px]">info</span>
            <span>Recommended Public Action: {currentBulletin.action}</span>
          </div>
        </div>
      </div>
    </div>
  );
};
