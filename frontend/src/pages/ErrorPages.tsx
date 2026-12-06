import { FileQuestion, ShieldAlert } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function UnauthorizedPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4">
      <Card className="w-full max-w-md text-center">
        <CardHeader>
          <div className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-destructive/10 text-destructive">
            <ShieldAlert className="h-6 w-6" />
          </div>
          <CardTitle className="text-lg">{t("errors.unauthorizedTitle")}</CardTitle>
          <CardDescription>{t("errors.unauthorizedDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="flex justify-center gap-2">
          <Button variant="accent" onClick={() => navigate("/")}>
            {t("common.backToHome")}
          </Button>
          <Button variant="outline" onClick={() => navigate("/login")}>
            {t("common.signIn")}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}

export function NotFoundPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4">
      <Card className="w-full max-w-md text-center">
        <CardHeader>
          <div className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
            <FileQuestion className="h-6 w-6" />
          </div>
          <CardTitle className="text-lg">{t("errors.notFoundTitle")}</CardTitle>
          <CardDescription>{t("errors.notFoundDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="flex justify-center gap-2">
          <Button variant="accent" onClick={() => navigate("/")}>
            {t("common.backToHome")}
          </Button>
          <Button variant="outline" onClick={() => navigate(-1)}>
            Go Back
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
