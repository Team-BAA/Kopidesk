// Generated from FastAPI by npm run types:generate. Do not edit.
export interface paths {
    "/desks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Readable Desks */
        get: operations["list_readable_desks_desks_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/brief": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read Brief */
        get: operations["read_brief_desks__desk_id__brief_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/stories/{story_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read Story */
        get: operations["read_story_desks__desk_id__stories__story_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/stories/{story_id}/questions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ask Story */
        post: operations["ask_story_desks__desk_id__stories__story_id__questions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/source-health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read Source Health */
        get: operations["read_source_health_desks__desk_id__source_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/audio/{digest}/voices": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Audio Voices */
        get: operations["audio_voices_desks_audio__digest__voices_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/briefs/{brief_id}/translations/{locale}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read Translation */
        get: operations["read_translation_desks__desk_id__briefs__brief_id__translations__locale__get"];
        put?: never;
        /** Prepare Translation */
        post: operations["prepare_translation_desks__desk_id__briefs__brief_id__translations__locale__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/briefs/{brief_id}/email": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Send Brief Email */
        post: operations["send_brief_email_desks__desk_id__briefs__brief_id__email_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/demo/outage-sources": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List playable outage snapshots for the presenter */
        get: operations["outage_sources_desks__desk_id__demo_outage_sources_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/demo/sources/{source_id}/outage": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Enable a simulated outage (test) */
        post: operations["activate_desks__desk_id__demo_sources__source_id__outage_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/demo/sources/{source_id}/rerun": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Re-run the selected source's outage test */
        post: operations["rerun_desks__desk_id__demo_sources__source_id__rerun_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/demo/reset": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reset all demo tests to the normal brief */
        post: operations["reset_desks__desk_id__demo_reset_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/replacements": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Current */
        get: operations["current_desks__desk_id__replacements_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/replacements/{source_id}/suggest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Suggest */
        post: operations["suggest_desks__desk_id__replacements__source_id__suggest_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/replacements/{card_id}/{decision}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Decide */
        post: operations["decide_desks__desk_id__replacements__card_id___decision__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/drafts/{draft_id}/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Approve Draft */
        post: operations["approve_draft_desks_drafts__draft_id__approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/demo-backup": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read Demo Backup */
        get: operations["read_demo_backup_desks_demo_backup_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/approved": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read Run Desk */
        get: operations["read_run_desk_desks__desk_id__approved_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/collection": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Collection Status */
        get: operations["collection_status_desks__desk_id__collection_get"];
        put?: never;
        /** Start Collection */
        post: operations["start_collection_desks__desk_id__collection_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/drafts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Propose Desk */
        post: operations["propose_desk_desks_drafts_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/drafts/{draft_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Load Draft */
        get: operations["load_draft_desks_drafts__draft_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/drafts/{draft_id}/vet": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Vet Draft
         * @description Vet remaining sources. Poll GET /desks/drafts/{id} for saved progress.
         */
        post: operations["vet_draft_desks_drafts__draft_id__vet_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/desks/{desk_id}/demo/plant-an-error": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Toggle */
        put: operations["toggle_desks__desk_id__demo_plant_an_error_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AnswerSource */
        AnswerSource: {
            /** Article Id */
            article_id: string;
            /** Outlet */
            outlet: string;
            /**
             * Url
             * Format: uri
             */
            url: string;
            /** Sentences */
            sentences: components["schemas"]["Sentence"][];
        };
        /** Approval */
        Approval: {
            /** Name */
            name?: string | null;
            /** Pinned Stories */
            pinned_stories?: string[];
            /**
             * Demo Backup
             * @default false
             */
            demo_backup: boolean;
            /** Javascript Source Indices */
            javascript_source_indices?: number[];
        };
        /** Article */
        Article: {
            id: components["schemas"]["Text"];
            source_id: components["schemas"]["Text"];
            outlet: components["schemas"]["Text"];
            /**
             * Url
             * Format: uri
             */
            url: string;
            language: components["schemas"]["Language"];
            source_type: components["schemas"]["SourceType"];
            read_depth: components["schemas"]["ReadDepth"];
            /** Sentences */
            sentences: components["schemas"]["Sentence"][];
        };
        /** @enum {string} */
        ArticleExtractor: "trafilatura" | "crawl4ai";
        /** AudioFile */
        AudioFile: {
            file: components["schemas"]["Text"];
            /** Duration Seconds */
            duration_seconds: number;
        };
        /** @enum {string} */
        AudioPreset: "anchor" | "exec60" | "podcast";
        /** Brief */
        Brief: {
            id: components["schemas"]["Text"];
            desk_id: components["schemas"]["Text"];
            desk_name: components["schemas"]["Text"];
            kind: components["schemas"]["BriefKind"];
            /**
             * Run At
             * Format: date-time
             */
            run_at: string;
            funnel: components["schemas"]["Funnel"];
            /** Stories */
            stories: components["schemas"]["Story"][];
            /** Withheld Stories */
            withheld_stories?: components["schemas"]["Story"][];
            /** Threads */
            threads: components["schemas"]["Thread"][];
            /** Corrections */
            corrections: components["schemas"]["Correction"][];
            /** Left Out */
            left_out: components["schemas"]["LeftOutItem"][];
            /** Talking Points */
            talking_points: components["schemas"]["Text"][];
            /** Quiet Day */
            quiet_day: boolean;
            coverage_footer: components["schemas"]["Text"];
            run_metrics?: components["schemas"]["RunMetrics"] | null;
            /** Source Health */
            source_health: components["schemas"]["SourceHealth"][];
            /** Audio */
            audio: {
                [key: string]: components["schemas"]["AudioFile"];
            };
            quote_glosses?: components["schemas"]["QuoteGlosses"];
        };
        /** @enum {string} */
        BriefKind: "normal" | "outage_test" | "planted_error_test";
        /** CitedLine */
        CitedLine: {
            text: components["schemas"]["Text"];
            /** Claim Ids */
            claim_ids: components["schemas"]["Text"][];
        };
        /** Claim */
        Claim: {
            /** @default unconfirmed */
            label: components["schemas"]["StoryLabel"];
            id: components["schemas"]["Text"];
            text: components["schemas"]["Text"];
            /** Evidence */
            evidence: (components["schemas"]["Evidence"] | components["schemas"]["PendingCitation"])[];
        };
        /** CollectionRequest */
        CollectionRequest: {
            /**
             * Lookback Days
             * @constant
             */
            lookback_days: 7;
        };
        /** CollectionStatus */
        CollectionStatus: {
            /**
             * State
             * @default idle
             * @enum {string}
             */
            state: "idle" | "running" | "complete" | "failed";
            /**
             * Message
             * @default
             */
            message: string;
            /** Brief Id */
            brief_id?: string | null;
        };
        /** Correction */
        Correction: {
            story_id: components["schemas"]["Text"];
            before: components["schemas"]["Text"];
            after: components["schemas"]["Text"] | null;
            /** Evidence */
            evidence: components["schemas"]["Evidence"][];
            /**
             * Planted
             * @default false
             */
            planted: boolean;
        };
        /** Desk */
        Desk: {
            id: components["schemas"]["Text"];
            name: components["schemas"]["Text"];
            industry: components["schemas"]["Text"];
            company_lens: components["schemas"]["Text"];
            /** Regions */
            regions: components["schemas"]["Text"][];
            /** Languages */
            languages: components["schemas"]["Language"][];
            /** Roles */
            roles: components["schemas"]["Role"][];
            /** Sources */
            sources: components["schemas"]["DeskSource"][];
            /** Watchlist */
            watchlist: components["schemas"]["Text"][];
            /** Signals */
            signals: components["schemas"]["Text"][];
            /** Exclusions */
            exclusions: components["schemas"]["Text"][];
            /** Pinned Thread Ids */
            pinned_thread_ids: components["schemas"]["Text"][];
            /** Pinned Stories */
            pinned_stories?: components["schemas"]["PinnedStory"][];
            /**
             * Status
             * @default unreviewed
             * @enum {string}
             */
            status: "unreviewed" | "approved";
        };
        /** DeskRequest */
        DeskRequest: {
            /** Industry */
            industry: string;
            /** Company Lens */
            company_lens: string;
            /** Regions */
            regions: string[];
            /** Languages */
            languages: ("en" | "ms" | "zh")[];
            /** Roles */
            roles: ("executive" | "finance" | "sales")[];
        };
        /** DeskSource */
        DeskSource: {
            id: components["schemas"]["Text"];
            name: components["schemas"]["Text"];
            /**
             * Url
             * Format: uri
             */
            url: string;
            language: components["schemas"]["Language"];
            source_type: components["schemas"]["SourceType"];
            /** Feed Address */
            feed_address?: string | null;
            /** @default trafilatura */
            article_extractor: components["schemas"]["ArticleExtractor"];
        };
        /** DeskSummary */
        DeskSummary: {
            id: components["schemas"]["Text"];
            name: components["schemas"]["Text"];
        };
        /** Disagreement */
        Disagreement: {
            /** Article Ids */
            article_ids: components["schemas"]["Text"][];
            description: components["schemas"]["Text"];
        };
        /** DraftClaim */
        DraftClaim: {
            text: components["schemas"]["Text"];
            /** Article Ids */
            article_ids: components["schemas"]["Text"][];
        };
        /** DraftDesk */
        DraftDesk: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Status
             * @default draft
             * @constant
             */
            status: "draft";
            request: components["schemas"]["DeskRequest"];
            proposal: components["schemas"]["Proposal"];
            /** Used Candidate List */
            used_candidate_list: boolean;
            /** Scorecard */
            scorecard?: components["schemas"]["ScorecardRow"][];
        };
        /** @enum {string} */
        EditionLocale: "ms" | "cmn-Hans" | "yue-Hant";
        EmailLanguage: "en" | components["schemas"]["EditionLocale"];
        /** @enum {string} */
        EnglishVoice: "british" | "american";
        /** Evidence */
        Evidence: {
            article_id: components["schemas"]["Text"];
            /**
             * Status
             * @default assessed
             * @constant
             */
            status: "assessed";
            verdict: components["schemas"]["Verdict"];
            /** Sentence Numbers */
            sentence_numbers: number[];
            reason?: components["schemas"]["Text"] | null;
            /**
             * Quote Check Passed
             * @default false
             */
            quote_check_passed: boolean;
            /**
             * Number Check Passed
             * @default false
             */
            number_check_passed: boolean;
        };
        /** Funnel */
        Funnel: {
            /** Articles */
            articles: number;
            /** Sources */
            sources: number;
            /** Languages */
            languages: number;
            /** Grouped Stories */
            grouped_stories: number;
            /** Published Stories */
            published_stories: number;
        };
        /** @enum {string} */
        GlossLanguage: "ms" | "zh";
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** @enum {string} */
        Language: "en" | "ms" | "zh";
        /** LeftOutItem */
        LeftOutItem: {
            title: components["schemas"]["Text"];
            reason: components["schemas"]["Text"];
        };
        /** PendingCitation */
        PendingCitation: {
            article_id: components["schemas"]["Text"];
            /**
             * Status
             * @constant
             */
            status: "pending";
        };
        /** PinnedStory */
        PinnedStory: {
            id: components["schemas"]["Text"];
            note: components["schemas"]["Text"];
        };
        /** PlantSwitch */
        PlantSwitch: {
            /** Enabled */
            enabled: boolean;
        };
        /** PreparedOutage */
        PreparedOutage: {
            /** Source Id */
            source_id: string;
            /** Name */
            name: string;
            /** Brief Id */
            brief_id: string;
        };
        /** Proposal */
        Proposal: {
            /** Sources */
            sources: components["schemas"]["Source"][];
            watchlist: components["schemas"]["Watchlist"];
            /** Signals */
            signals: string[];
            /** Exclusions */
            exclusions: string[];
        };
        QuoteGlosses: {
            [key: string]: {
                [key: string]: components["schemas"]["Text"];
            };
        };
        /** @enum {string} */
        ReadDepth: "full_text" | "summary_only" | "web_search";
        /** ReplacementCard */
        ReplacementCard: {
            /** Id */
            id: string;
            original: components["schemas"]["DeskSource"];
            candidate: components["schemas"]["Source"];
            score: components["schemas"]["ScorecardRow"];
            /**
             * State
             * @default pending
             * @enum {string}
             */
            state: "pending" | "approved" | "ignored";
        };
        /** ReplacementReview */
        ReplacementReview: {
            /** Scope */
            scope: string;
            /** Eligible */
            eligible: string[];
            /** Cards */
            cards: components["schemas"]["ReplacementCard"][];
        };
        /** @enum {string} */
        Role: "executive" | "finance" | "sales";
        /** RunMetrics */
        RunMetrics: {
            /** Elapsed Seconds */
            elapsed_seconds: number;
            /** Input Tokens */
            input_tokens: number;
            /** Cached Input Tokens */
            cached_input_tokens: number;
            /** Output Tokens */
            output_tokens: number;
            /** Web Search Calls */
            web_search_calls: number;
            /** Audio Seconds */
            audio_seconds: number;
            /** Estimated Usd */
            estimated_usd: number;
            /** Partial */
            partial: boolean;
            /** Completed */
            completed: boolean;
        };
        /** ScorecardRow */
        ScorecardRow: {
            /** Source Index */
            source_index: number;
            /** Name */
            name: string;
            source_type: components["schemas"]["SourceType"];
            /**
             * Reachable
             * @default false
             */
            reachable: boolean;
            /** Fresh */
            fresh?: boolean | null;
            /** Latest Post */
            latest_post?: string | null;
            /** Posts Last 7 Days */
            posts_last_7_days?: number | null;
            /**
             * Sample Size
             * @default 0
             */
            sample_size: number;
            /** Relevance */
            relevance?: number | null;
            /**
             * Verdict
             * @default reject
             * @enum {string}
             */
            verdict: "accept" | "reject";
            /** Reason */
            reason: string;
        };
        /** SendBriefEmail */
        SendBriefEmail: {
            /** Recipient */
            recipient: string;
            kind: components["schemas"]["BriefKind"];
            language: components["schemas"]["EmailLanguage"];
        };
        /** Sentence */
        Sentence: {
            /** Number */
            number: number;
            text: components["schemas"]["Text"];
        };
        /** Source */
        Source: {
            /** Name */
            name: string;
            /** Site */
            site: string;
            /** Feed Address */
            feed_address: string | null;
            /**
             * Type
             * @enum {string}
             */
            type: "primary" | "trade" | "general" | "vendor";
            /**
             * Language
             * @enum {string}
             */
            language: "en" | "ms" | "zh";
        };
        /** SourceHealth */
        SourceHealth: {
            source_id: components["schemas"]["Text"];
            outlet: components["schemas"]["Text"];
            status: components["schemas"]["SourceStatus"];
            /** Last Fetch */
            last_fetch: string | null;
            fallback?: components["schemas"]["Text"] | null;
            reason?: components["schemas"]["Text"] | null;
            extractor?: components["schemas"]["ArticleExtractor"] | null;
            track_record: components["schemas"]["TrackRecord"];
            /**
             * Underperforming
             * @default false
             */
            underperforming: boolean;
        };
        /** @enum {string} */
        SourceStatus: "ok" | "degraded" | "down";
        /** @enum {string} */
        SourceType: "primary" | "trade" | "general" | "vendor";
        /** Story */
        Story: {
            id: components["schemas"]["Text"];
            headline: components["schemas"]["CitedLine"];
            /** Summary */
            summary: components["schemas"]["CitedLine"][];
            label: components["schemas"]["StoryLabel"];
            status: components["schemas"]["StoryStatus"];
            /** Updated Since */
            updated_since?: string | null;
            /** Why It Matters */
            why_it_matters: {
                [key: string]: components["schemas"]["Text"];
            };
            /** Articles */
            articles: components["schemas"]["Article"][];
            /** Claims */
            claims: components["schemas"]["Claim"][];
            /** Checked Claim Count */
            checked_claim_count: number;
            /** Disagreements */
            disagreements: components["schemas"]["Disagreement"][];
            draft: components["schemas"]["WriterDraft"];
            thread_id?: components["schemas"]["Text"] | null;
            /** Timeline Event Count */
            timeline_event_count?: number | null;
        };
        /** StoryAnswer */
        StoryAnswer: {
            /**
             * Label
             * @default Answer from the sources
             * @constant
             */
            label: "Answer from the sources";
            /** Covered */
            covered: boolean;
            /** Answer */
            answer: string;
            /** Sources */
            sources: components["schemas"]["AnswerSource"][];
        };
        /** @enum {string} */
        StoryLabel: "confirmed" | "reported" | "unconfirmed";
        /** StoryQuestion */
        StoryQuestion: {
            /** Question */
            question: string;
        };
        /** @enum {string} */
        StoryStatus: "new" | "updated";
        Text: string;
        /** Thread */
        Thread: {
            id: components["schemas"]["Text"];
            title: components["schemas"]["Text"];
            /** Story Ids */
            story_ids: components["schemas"]["Text"][];
            /** Events */
            events: components["schemas"]["TimelineEvent"][];
        };
        /** TimelineEvent */
        TimelineEvent: {
            /**
             * Date
             * Format: date
             */
            date: string;
            text: components["schemas"]["Text"];
            /**
             * Source Url
             * Format: uri
             */
            source_url: string;
        };
        /** TrackRecord */
        TrackRecord: {
            /** Fetched */
            fetched: number;
            /** Kept */
            kept: number;
            /** Passed Checking */
            passed_checking: number;
            /** Used */
            used: number;
            /** Failures */
            failures: number;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /** @enum {string} */
        Verdict: "supported" | "contradicted" | "not_in_source";
        /** Watchlist */
        Watchlist: {
            /** Companies */
            companies: string[];
            /** Customers */
            customers: string[];
            /** Regulators */
            regulators: string[];
        };
        /** WriterDraft */
        WriterDraft: {
            headline: components["schemas"]["Text"];
            /** Summary */
            summary: components["schemas"]["Text"][];
            /** Claims */
            claims: components["schemas"]["DraftClaim"][];
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    list_readable_desks_desks_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeskSummary"][];
                };
            };
        };
    };
    read_brief_desks__desk_id__brief_get: {
        parameters: {
            query?: {
                edition?: "current" | "normal";
                brief_id?: string | null;
            };
            header?: never;
            path: {
                desk_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Brief"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_story_desks__desk_id__stories__story_id__get: {
        parameters: {
            query?: {
                edition?: "current" | "normal";
                brief_id?: string | null;
            };
            header?: never;
            path: {
                story_id: string;
                desk_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Story"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ask_story_desks__desk_id__stories__story_id__questions_post: {
        parameters: {
            query?: {
                edition?: "current" | "normal";
                brief_id?: string | null;
            };
            header?: never;
            path: {
                story_id: string;
                desk_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StoryQuestion"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StoryAnswer"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_source_health_desks__desk_id__source_health_get: {
        parameters: {
            query?: {
                edition?: "current" | "normal";
                brief_id?: string | null;
            };
            header?: never;
            path: {
                desk_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SourceHealth"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    audio_voices_desks_audio__digest__voices_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                digest: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: components["schemas"]["AudioFile"];
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_translation_desks__desk_id__briefs__brief_id__translations__locale__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
                brief_id: string;
                locale: "ms" | "cmn-Hans" | "yue-Hant";
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Brief"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    prepare_translation_desks__desk_id__briefs__brief_id__translations__locale__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
                brief_id: string;
                locale: "ms" | "cmn-Hans" | "yue-Hant";
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Brief"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    send_brief_email_desks__desk_id__briefs__brief_id__email_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
                brief_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SendBriefEmail"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: string;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    outage_sources_desks__desk_id__demo_outage_sources_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PreparedOutage"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    activate_desks__desk_id__demo_sources__source_id__outage_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
                source_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Brief"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rerun_desks__desk_id__demo_sources__source_id__rerun_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
                source_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SourceHealth"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reset_desks__desk_id__demo_reset_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Brief"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    current_desks__desk_id__replacements_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReplacementReview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    suggest_desks__desk_id__replacements__source_id__suggest_post: {
        parameters: {
            query: {
                scope: string;
            };
            header?: never;
            path: {
                desk_id: string;
                source_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReplacementReview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    decide_desks__desk_id__replacements__card_id___decision__post: {
        parameters: {
            query: {
                scope: string;
            };
            header?: never;
            path: {
                desk_id: string;
                card_id: string;
                decision: "approve" | "ignore";
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReplacementReview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approve_draft_desks_drafts__draft_id__approve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                draft_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Approval"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Desk"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_demo_backup_desks_demo_backup_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Desk"];
                };
            };
        };
    };
    read_run_desk_desks__desk_id__approved_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Desk"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    collection_status_desks__desk_id__collection_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CollectionStatus"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_collection_desks__desk_id__collection_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CollectionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CollectionStatus"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    propose_desk_desks_drafts_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeskRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftDesk"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    load_draft_desks_drafts__draft_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                draft_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftDesk"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    vet_draft_desks_drafts__draft_id__vet_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                draft_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftDesk"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    toggle_desks__desk_id__demo_plant_an_error_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                desk_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PlantSwitch"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Brief"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
