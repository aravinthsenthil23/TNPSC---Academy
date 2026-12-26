import { request, toQueryString } from "@/services/api/http";

export interface DiscoveredPaperSource {
  title: string;
  url: string;
  snippet: string;
  engines: string[];
  pdf_candidate: boolean;
  scraped_excerpt: string | null;
  source_verified_by_domain: boolean;
}

export interface DiscoveredPaperSearch {
  query: string;
  results: DiscoveredPaperSource[];
  providers: string[];
  unavailable_providers: string[];
  official_only: boolean;
  scrape_status: "complete" | "no_page_content" | "crawler_unavailable" | "not_needed";
  scraped_count: number;
}

export type DiscoveredDocType = "question_paper" | "final_key" | "tentative_key" | "all";

export const researchApi = {
  async discoverPreviousPapers(
    query: string,
    year?: number,
    docType: DiscoveredDocType = "question_paper"
  ): Promise<DiscoveredPaperSearch> {
    const response = await request<{ data: DiscoveredPaperSearch }>(
      `/research/previous-papers${toQueryString({ query, year, doc_type: docType })}`
    );
    return response.data;
  },
};
