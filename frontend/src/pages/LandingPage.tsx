import { useEffect, useState } from "react";
import { ArrowRight, BarChart3, BookOpen, CheckCircle2, Languages, ShieldCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { BrandLogo } from "@/components/common/BrandLogo";
import { LanguageSwitcher } from "@/components/common/LanguageSwitcher";
import { ThemeToggle } from "@/components/common/ThemeToggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient } from "@/lib/api-client";
import type { TargetExamination } from "@/types";

export function LandingPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const [exams, setExams] = useState<TargetExamination[]>([]);

  useEffect(() => {
    void apiClient
      .listExaminations()
      .then(setExams)
      .catch(() => setExams([]));
  }, []);

  const pillars = [
    { icon: BookOpen, title: t("landing.pillar1Title"), description: t("landing.pillar1Desc") },
    { icon: Languages, title: t("landing.pillar2Title"), description: t("landing.pillar2Desc") },
    { icon: ShieldCheck, title: t("landing.pillar3Title"), description: t("landing.pillar3Desc") },
    { icon: BarChart3, title: t("landing.pillar4Title"), description: t("landing.pillar4Desc") },
  ];

  const isTamil = i18n.language === "ta";

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="sticky top-0 z-30 border-b bg-card/95 backdrop-blur-xs">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-2 px-3 sm:px-6 lg:px-8">
          <Link to="/" className="min-w-0 shrink focus-visible:outline-none">
            <BrandLogo />
          </Link>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-3">
            <LanguageSwitcher />
            <ThemeToggle />
            <Button
              variant="ghost"
              size="sm"
              className="hidden sm:inline-flex"
              onClick={() => navigate("/login")}
            >
              {t("common.signIn")}
            </Button>
            <Button
              variant="accent"
              size="sm"
              className="px-2.5 text-xs sm:px-3 sm:text-sm"
              onClick={() => navigate("/register")}
            >
              {t("common.register")}
            </Button>
          </div>
        </div>
      </header>

      <main>
        <section className="border-b bg-card/50">
          <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
            <div className="max-w-3xl">
              <Badge variant="accent" className="mb-4">
                {t("landing.badge")}
              </Badge>
              <h1 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl lg:text-5xl">
                {t("landing.heroTitle")}
              </h1>
              <p className="mt-5 text-base leading-relaxed text-muted-foreground sm:text-lg">
                {t("landing.heroSubtitle")}
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Button size="lg" variant="accent" onClick={() => navigate("/register")}>
                  {t("landing.primaryCta")}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
                <Button size="lg" variant="outline" onClick={() => navigate("/login")}>
                  {t("landing.secondaryCta")}
                </Button>
              </div>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <h2 className="text-2xl font-semibold tracking-tight">{t("landing.pillarsTitle")}</h2>
            <p className="mt-2 text-sm text-muted-foreground">{t("landing.pillarsSubtitle")}</p>
          </div>

          <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {pillars.map((pillar) => {
              const Icon = pillar.icon;
              return (
                <Card key={pillar.title} className="h-full">
                  <CardHeader>
                    <div className="mb-2 flex h-9 w-9 items-center justify-center rounded-md bg-accent/10 text-accent">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <CardTitle>{pillar.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <CardDescription className="leading-relaxed">
                      {pillar.description}
                    </CardDescription>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </section>

        <section className="border-t bg-card/40">
          <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
            <h2 className="text-xl font-semibold tracking-tight">{t("landing.tracksTitle")}</h2>
            <div className="mt-6 grid gap-4 md:grid-cols-3">
              {exams.length > 0 ? (
                exams.map((track) => (
                  <div
                    key={track.id}
                    className="flex items-start gap-3 rounded-lg border bg-card p-4"
                  >
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" />
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold">
                          {isTamil ? track.name_ta : track.name_en}
                        </span>
                      </div>
                      {track.description_en && (
                        <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                          {track.description_en}
                        </p>
                      )}
                    </div>
                  </div>
                ))
              ) : (
                <p className="text-sm text-muted-foreground">
                  Examination tracks load dynamically from the TNPSC AI Academy API.
                </p>
              )}
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t bg-card">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-2 px-4 py-6 text-xs text-muted-foreground sm:flex-row sm:px-6 lg:px-8">
          <span>{t("landing.footerNotice")}</span>
          <span>English & தமிழ் · Phase 2</span>
        </div>
      </footer>
    </div>
  );
}
