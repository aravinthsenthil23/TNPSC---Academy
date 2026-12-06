import { Languages } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";

export function LanguageSwitcher() {
  const { i18n } = useTranslation();
  const isTamil = i18n.language === "ta";

  const toggleLanguage = () => {
    const nextLang = isTamil ? "en" : "ta";
    void i18n.changeLanguage(nextLang);
  };

  return (
    <Button
      variant="outline"
      size="sm"
      onClick={toggleLanguage}
      aria-label={isTamil ? "Switch language to English" : "மொழியை தமிழுக்கு மாற்றவும்"}
      className="gap-1.5 px-2 text-xs font-medium sm:px-3"
    >
      <Languages className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
      <span>{isTamil ? "தமிழ்·EN" : "EN·தமிழ்"}</span>
    </Button>
  );
}
