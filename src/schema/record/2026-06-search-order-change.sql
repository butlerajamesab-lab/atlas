-- RECORD ONLY. Do not run this file. It is not a migration.
--
-- One change to Atlas's live database between June 2, 09:29 and June 3, 20:49
-- UTC, 2026 is in no migration list and no repository. The statement itself is
-- lost. What it left behind can still be read, because everything it touched
-- carries the same transaction mark: 21 functions, whose search order it set
-- to pg_catalog, public, atlas, and 18 public views, which it rebuilt.
--
-- Below are those definitions as the database gave them on December 24, 2026.
-- Each has its fingerprint, the md5 of pg_get_functiondef(oid) for a function
-- and of pg_get_viewdef(oid, true) for a view, so it can be checked against
-- the live database. They show what the change left, not what was there before
-- it, and not who may use each one.
--
-- Four more public views were changed again on December 24, 2026, so they no
-- longer carry the June mark, and whether June rebuilt them too can't be read
-- any more: civic_map_signals, entity_registry, v_case_detail and
-- v_civicmap_pins. They are at the end, as they were just before that change.
--
-- Why it matters: atlas.bridge_sync_entity_to_lighthouse() and
-- atlas.compute_entity_risk_tier() read civic_map_signals.severity_score. With
-- public searched before atlas they find the public view, where that column is
-- called score, and stop. See ../20261224_entity_registry_trigger_off.sql.

-- ===== The trigger on atlas.entity_registry, December 24, 2026 =====

CREATE TRIGGER trg_bridge_entity AFTER INSERT OR UPDATE ON atlas.entity_registry FOR EACH ROW EXECUTE FUNCTION atlas.bridge_sync_entity_to_lighthouse();

-- ===== 21 functions =====

-- function atlas.bridge_emit_signal_v1 fingerprint 7b08ed7223ba2558fa62f24bcbff2cb6
CREATE OR REPLACE FUNCTION atlas.bridge_emit_signal_v1()
 RETURNS trigger
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_bridge_hash TEXT;
    v_source_connector_id UUID;
    v_raw_record_id UUID;
    v_statute_id UUID;
    v_rule_id TEXT;
    v_generation_method TEXT;
    v_record_origin TEXT;
    v_verification_status TEXT;
    v_confidence NUMERIC(5,4);
    v_severity TEXT;
BEGIN
    -- Build deterministic bridge hash from signal lineage
    v_bridge_hash := md5(
        COALESCE(NEW.signal_id::TEXT, '') || '|' ||
        COALESCE(NEW.detected_at::TEXT, '') || '|' ||
        COALESCE(NEW.jurisdiction_raw_value, '') || '|' ||
        COALESCE(NEW.severity, '') || '|' ||
        COALESCE(NEW.signal_type, '')
    );

    -- Skip if already emitted (idempotency check via audit table)
    IF EXISTS (
        SELECT 1 FROM atlas.bridge_operational_audit
        WHERE bridge_hash = v_bridge_hash
    ) THEN
        RETURN NEW;
    END IF;

    -- Resolve deterministic UUIDs
    v_source_connector_id := COALESCE(
        NEW.source_connector_id,
        uuid_generate_v5('c4d3870c-ed9e-581d-a09f-1a49d907f95e'::uuid,
            COALESCE(NEW.source_table, 'atlas') || ':' || COALESCE(NEW.source_record_id, NEW.signal_id::TEXT))
    );

    v_raw_record_id := COALESCE(
        NEW.raw_record_id,
        uuid_generate_v5('9b244453-7c1b-5ec9-ba16-19a1241feb91'::uuid,
            COALESCE(NEW.source_record_id, NEW.signal_id::TEXT))
    );

    v_statute_id := COALESCE(
        NEW.statute_id,
        uuid_generate_v5('049037fa-6682-5046-9020-39bc55ff37e9'::uuid,
            COALESCE(NEW.signal_type, 'unknown'))
    );

    v_rule_id := COALESCE(NEW.rule_id, NEW.signal_type || '_v1');
    v_generation_method := COALESCE(NEW.generation_method, 'deterministic_rule');
    v_record_origin := COALESCE(NEW.record_origin, 'streaming_investigation');
    v_verification_status := COALESCE(NEW.verification_status, 'verified');
    v_confidence := COALESCE(NEW.confidence_score, NEW.severity_score, 0.5);
    v_severity := COALESCE(NEW.severity,
        CASE
            WHEN v_confidence >= 0.9 THEN 'critical'
            WHEN v_confidence >= 0.8 THEN 'high'
            WHEN v_confidence >= 0.7 THEN 'medium'
            WHEN v_confidence >= 0.5 THEN 'low'
            ELSE 'info'
        END
    );

    -- Emit to canonical bridge table (idempotent on atlas_signal_id)
    INSERT INTO public.atlas_lighthouse_signal_bridge_v1 (
        atlas_signal_id,
        signal_type,
        source_system,
        bridge_version,
        source_connector_id,
        raw_record_id,
        statute_id,
        entity_ids,
        jurisdiction_raw_value,
        jurisdiction_id,
        source_url,
        detected_at,
        confidence_score,
        severity,
        signal_status,
        rule_id,
        rule_version,
        generation_method,
        record_origin,
        verification_status,
        evidence_payload,
        provenance_metadata,
        atlas_metadata_json,
        atlas_signal_dedup_key,
        source_view,
        bridge_metadata
    ) VALUES (
        NEW.signal_id,
        NEW.signal_type,
        'atlas',
        'atlas_lighthouse_bridge_v1',
        v_source_connector_id,
        v_raw_record_id,
        v_statute_id,
        COALESCE(NEW.entity_ids, ARRAY[]::TEXT[]),
        NEW.jurisdiction_raw_value,
        NEW.jurisdiction_id::TEXT,
        COALESCE(NEW.source_url, ''),
        COALESCE(NEW.detected_at, NOW()),
        v_confidence,
        v_severity,
        COALESCE(NEW.signal_status, 'active'),
        v_rule_id,
        COALESCE(NEW.rule_version, 'v1'),
        v_generation_method,
        v_record_origin,
        v_verification_status,
        COALESCE(NEW.evidence_payload, '{}'::jsonb),
        COALESCE(NEW.provenance_metadata, '{}'::jsonb),
        COALESCE(NEW.metadata_json, '{}'::jsonb),
        COALESCE(NEW.signal_dedup_key, 'atlas|' || NEW.signal_id::TEXT),
        'public.v_civic_map_signals_production',
        jsonb_build_object(
            'hook', 'bridge_emit_signal_v1',
            'bridge_id', 'atlas-to-lighthouse',
            'bridge_hash', v_bridge_hash,
            'source_table', 'atlas.civic_map_signals',
            'emitted_at', NOW()
        )
    )
    ON CONFLICT (atlas_signal_id) DO NOTHING;

    -- Log to operational audit (use DO NOTHING to avoid partial index issue)
    INSERT INTO atlas.bridge_operational_audit (
        signal_id, signal_type, bridge_hash, emitted_at,
        jurisdiction, confidence_score, severity, processing_status, metadata
    ) VALUES (
        NEW.signal_id, NEW.signal_type, v_bridge_hash, NOW(),
        NEW.jurisdiction_raw_value, v_confidence, v_severity, 'emitted',
        jsonb_build_object('source_table', NEW.source_table, 'rule_id', v_rule_id)
    )
    ON CONFLICT (bridge_hash) DO NOTHING;

    RETURN NEW;

EXCEPTION WHEN OTHERS THEN
    -- Log failure without ON CONFLICT to avoid constraint issues
    BEGIN
        INSERT INTO atlas.bridge_operational_audit (
            signal_id, signal_type, bridge_hash, emitted_at, processing_status, failure_reason
        ) VALUES (
            NEW.signal_id, NEW.signal_type, v_bridge_hash, NOW(), 'failed', SQLERRM
        );
    EXCEPTION WHEN OTHERS THEN
        -- Silently ignore audit failure — do not block the original INSERT
        NULL;
    END;
    RETURN NEW;
END;
$function$;

-- function atlas.bridge_push_action_to_lighthouse fingerprint e0c5944c01602cf2f594e26d4aa8fb54
CREATE OR REPLACE FUNCTION atlas.bridge_push_action_to_lighthouse()
 RETURNS trigger
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
BEGIN
    -- Only push actionable items (not system/maintenance actions)
    IF NEW.action_type IN ('corruption_investigation', 'displacement_alert', 'facility_closure_risk',
                           'water_crisis_alert', 'benefit_access_gap', 'legal_aid_escalation',
                           'regulatory_capture_detected', 'judicial_anomaly_flagged') THEN

        INSERT INTO lighthouse_cases (
            atlas_action_id,
            case_type,
            case_title,
            case_description,
            severity_score,
            priority_score,
            geography_key,
            jurisdiction,
            source_domain,
            source_reference_id,
            source_reference_table,
            atlas_created_at
        )
        SELECT
            NEW.action_id,
            NEW.action_type,
            COALESCE(NEW.action_details->>'title', NEW.action_type),
            COALESCE(NEW.action_details->>'description', 'Auto-generated from Atlas detection'),
            COALESCE((NEW.priority_score::DECIMAL / 1000), 0.50),
            NEW.priority_score,
            NEW.action_details->>'geography_key',
            NEW.action_details->>'jurisdiction',
            NEW.source_domain,
            NEW.source_reference_id,
            NEW.source_reference_table,
            NEW.created_at
        ON CONFLICT (atlas_action_id) DO UPDATE SET
            severity_score = EXCLUDED.severity_score,
            priority_score = EXCLUDED.priority_score,
            case_description = EXCLUDED.case_description,
            last_activity_at = NOW();
    END IF;

    RETURN NEW;
END;
$function$;

-- function atlas.bridge_push_resources_to_lighthouse fingerprint 4bb66843cc3fc41d133d20b00aad24e4
CREATE OR REPLACE FUNCTION atlas.bridge_push_resources_to_lighthouse()
 RETURNS integer
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_count INT := 0;
BEGIN
    -- Food banks as resource pins
    INSERT INTO lighthouse_map_pins (
        geography_key, pin_type, pin_subtype, title, description,
        latitude, longitude, color_hex, atlas_updated_at, expires_at
    )
    SELECT
        COALESCE(lr.geography_key, 'us-wa-king-county'),
        'resource',
        'food_bank',
        fb.pantry_name,
        'Serves: ' || COALESCE(fb.languages, 'English') ||
        CASE WHEN fb.serves_children THEN ', Children' ELSE '' END ||
        CASE WHEN fb.serves_seniors THEN ', Seniors' ELSE '' END ||
        CASE WHEN fb.serves_homeless THEN ', Homeless' ELSE '' END ||
        '. Hours: ' || COALESCE(fb.hours, 'Call for hours'),
        fb.latitude,
        fb.longitude,
        '#10b981',
        fb.updated_at,
        NOW() + INTERVAL '7 days'
    FROM food_banks fb
    LEFT JOIN location_registry lr ON fb.pantry_name = lr.address_raw  -- simplified join
    WHERE fb.latitude IS NOT NULL AND fb.longitude IS NOT NULL
    ON CONFLICT (geography_key, pin_type, entity_id, signal_id) DO UPDATE SET
        title = EXCLUDED.title,
        description = EXCLUDED.description,
        atlas_updated_at = EXCLUDED.atlas_updated_at,
        expires_at = EXCLUDED.expires_at;

    GET DIAGNOSTICS v_count = ROW_COUNT;

    -- Benefits offices as resource pins
    INSERT INTO lighthouse_map_pins (
        geography_key, pin_type, pin_subtype, title, description,
        latitude, longitude, color_hex, atlas_updated_at, expires_at
    )
    SELECT
        COALESCE(lr.geography_key, 'us-wa'),
        'resource',
        'benefits_office',
        bo.office_name,
        'Program: ' || bo.program_type ||
        '. Walk-in: ' || COALESCE(bo.walk_in::TEXT, 'Unknown') ||
        '. Appointment: ' || COALESCE(bo.appointment_required::TEXT, 'Unknown') ||
        '. Phone: ' || COALESCE(bo.phone, 'N/A'),
        bo.latitude,
        bo.longitude,
        '#3b82f6',
        bo.updated_at,
        NOW() + INTERVAL '7 days'
    FROM benefits_offices bo
    LEFT JOIN location_registry lr ON bo.office_name = lr.address_raw
    WHERE bo.latitude IS NOT NULL AND bo.longitude IS NOT NULL
    ON CONFLICT (geography_key, pin_type, entity_id, signal_id) DO UPDATE SET
        title = EXCLUDED.title,
        description = EXCLUDED.description,
        atlas_updated_at = EXCLUDED.atlas_updated_at;

    -- Legal aid as resource pins
    INSERT INTO lighthouse_map_pins (
        geography_key, pin_type, pin_subtype, title, description,
        latitude, longitude, color_hex, atlas_updated_at, expires_at
    )
    SELECT
        COALESCE(lr.geography_key, 'us-wa'),
        'resource',
        'legal_aid',
        lap.provider_name,
        'Service: ' || lap.service_type ||
        '. Same-day: ' || COALESCE(lap.same_day_intake::TEXT, 'Unknown') ||
        '. FPL threshold: ' || COALESCE(lap.income_threshold_fpl::TEXT, 'Unknown') ||
        '. Phone: ' || COALESCE(lap.phone, 'N/A'),
        NULL,  -- legal aid may not have lat/lon yet
        NULL,
        '#8b5cf6',
        lap.updated_at,
        NOW() + INTERVAL '7 days'
    FROM legal_aid_providers lap
    LEFT JOIN location_registry lr ON lap.provider_name = lr.address_raw
    ON CONFLICT (geography_key, pin_type, entity_id, signal_id) DO UPDATE SET
        title = EXCLUDED.title,
        description = EXCLUDED.description,
        atlas_updated_at = EXCLUDED.atlas_updated_at;

    RETURN v_count;
END;
$function$;

-- function atlas.bridge_rebuild_map_pins fingerprint d06763361451bb248a08168badeb368a
CREATE OR REPLACE FUNCTION atlas.bridge_rebuild_map_pins()
 RETURNS integer
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_count INT := 0;
BEGIN
    -- Clear expired pins
    DELETE FROM lighthouse_map_pins WHERE expires_at < NOW();

    -- Insert signal pins
    INSERT INTO lighthouse_map_pins (
        geography_key, pin_type, pin_subtype, title, description,
        severity, signal_id, latitude, longitude, color_hex, atlas_updated_at, expires_at
    )
    SELECT
        s.geography_key,
        'signal',
        s.signal_type,
        s.signal_type || ' in ' || COALESCE(g.geography_name, s.geography_key),
        COALESCE(s.metadata_json->>'narrative_summary', s.signal_type),
        s.severity_score,
        s.signal_id,
        lr.latitude,
        lr.longitude,
        CASE
            WHEN s.severity_score >= 0.90 THEN '#7f1d1d'
            WHEN s.severity_score >= 0.75 THEN '#dc2626'
            WHEN s.severity_score >= 0.60 THEN '#f59e0b'
            ELSE '#10b981'
        END,
        s.detected_at,
        s.detected_at + INTERVAL '90 days'
    FROM civic_map_signals s
    LEFT JOIN geography_registry g ON s.geography_key = g.geography_key
    LEFT JOIN location_registry lr ON g.geography_key = lr.geography_key
    WHERE s.active = TRUE
      AND s.detected_at >= CURRENT_DATE - 30
    ON CONFLICT (geography_key, pin_type, entity_id, signal_id) DO UPDATE SET
        severity = EXCLUDED.severity,
        description = EXCLUDED.description,
        atlas_updated_at = EXCLUDED.atlas_updated_at,
        expires_at = EXCLUDED.expires_at;

    GET DIAGNOSTICS v_count = ROW_COUNT;

    -- Insert entity pins (high-risk only)
    INSERT INTO lighthouse_map_pins (
        geography_key, pin_type, pin_subtype, title, description,
        severity, entity_id, latitude, longitude, color_hex, atlas_updated_at, expires_at
    )
    SELECT
        lr.geography_key,
        'entity',
        er.entity_type,
        er.primary_name,
        'Entity active in ' || er.jurisdiction_count || ' jurisdictions',
        COALESCE(le.risk_score, 0.00),
        er.entity_id,
        lr.latitude,
        lr.longitude,
        CASE
            WHEN le.risk_score >= 0.90 THEN '#7f1d1d'
            WHEN le.risk_score >= 0.75 THEN '#dc2626'
            WHEN le.risk_score >= 0.60 THEN '#f59e0b'
            ELSE '#3b82f6'
        END,
        er.updated_at,
        NOW() + INTERVAL '30 days'
    FROM entity_registry er
    JOIN location_registry lr ON er.entity_id = lr.entity_id
    LEFT JOIN lighthouse_entities le ON er.entity_id = le.entity_id
    WHERE le.risk_tier IN ('high', 'critical')
      OR er.jurisdiction_count >= 3
    ON CONFLICT (geography_key, pin_type, entity_id, signal_id) DO UPDATE SET
        severity = EXCLUDED.severity,
        atlas_updated_at = EXCLUDED.atlas_updated_at;

    -- Insert case pins
    INSERT INTO lighthouse_map_pins (
        geography_key, pin_type, pin_subtype, title, description,
        severity, case_id, latitude, longitude, color_hex, atlas_updated_at, expires_at
    )
    SELECT
        lc.geography_key,
        'case',
        lc.case_type,
        lc.case_title,
        lc.case_description,
        lc.severity_score,
        lc.case_id,
        lr.latitude,
        lr.longitude,
        '#8b5cf6',
        lc.atlas_created_at,
        NOW() + INTERVAL '60 days'
    FROM lighthouse_cases lc
    LEFT JOIN location_registry lr ON lc.primary_entity_id = lr.entity_id
    WHERE lc.case_status IN ('open', 'investigating', 'escalated')
    ON CONFLICT (geography_key, pin_type, entity_id, signal_id) DO UPDATE SET
        severity = EXCLUDED.severity,
        atlas_updated_at = EXCLUDED.atlas_updated_at;

    RETURN v_count;
END;
$function$;

-- function atlas.bridge_sync_all_to_lighthouse fingerprint fa50181f4f12e9e7e05500bd1a0ed52a
CREATE OR REPLACE FUNCTION atlas.bridge_sync_all_to_lighthouse()
 RETURNS jsonb
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_signals INT;
    v_entities INT;
    v_cases INT;
    v_pins INT;
    v_resources INT;
BEGIN
    -- Signals are auto-synced via trigger, but we can force a rebuild
    SELECT COUNT(*) INTO v_signals FROM lighthouse_signals WHERE lighthouse_status = 'new';

    -- Entities are auto-synced via trigger
    SELECT COUNT(*) INTO v_entities FROM lighthouse_entities WHERE risk_tier IN ('high', 'critical');

    -- Cases are auto-synced via trigger
    SELECT COUNT(*) INTO v_cases FROM lighthouse_cases WHERE case_status IN ('open', 'investigating');

    -- Rebuild map pins
    SELECT bridge_rebuild_map_pins() INTO v_pins;

    -- Push resources
    SELECT bridge_push_resources_to_lighthouse() INTO v_resources;

    RETURN jsonb_build_object(
        'signals_synced', v_signals,
        'high_risk_entities', v_entities,
        'active_cases', v_cases,
        'map_pins_rebuilt', v_pins,
        'resource_pins', v_resources,
        'synced_at', NOW()
    );
END;
$function$;

-- function atlas.bridge_sync_entity_to_lighthouse fingerprint b854c7667c1519a73a02874da4ef81ca
CREATE OR REPLACE FUNCTION atlas.bridge_sync_entity_to_lighthouse()
 RETURNS trigger
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_risk_score DECIMAL(3,2);
    v_risk_tier VARCHAR(16);
BEGIN
    -- Compute risk from signal history
    SELECT COALESCE(MAX(severity_score), 0.00)
    INTO v_risk_score
    FROM civic_map_signals
    WHERE metadata_json->>'entity_id' = NEW.entity_id
;

    v_risk_tier := compute_entity_risk_tier(NEW.entity_id);

    INSERT INTO lighthouse_entities (
        entity_id, entity_type, primary_name, canonical_address,
        canonical_email, canonical_phone, jurisdiction_count,
        source_systems, first_seen_jurisdiction, last_verified,
        is_active, atlas_updated_at, risk_score, risk_tier
    )
    VALUES (
        NEW.entity_id, NEW.entity_type, NEW.primary_name, NEW.canonical_address,
        NEW.canonical_email, NEW.canonical_phone, NEW.jurisdiction_count,
        NEW.source_systems, NEW.first_seen_jurisdiction, NEW.last_verified,
        NEW.is_active, NEW.updated_at, v_risk_score, v_risk_tier
    )
    ON CONFLICT (entity_id) DO UPDATE SET
        primary_name = EXCLUDED.primary_name,
        canonical_address = EXCLUDED.canonical_address,
        canonical_email = EXCLUDED.canonical_email,
        canonical_phone = EXCLUDED.canonical_phone,
        jurisdiction_count = EXCLUDED.jurisdiction_count,
        source_systems = EXCLUDED.source_systems,
        last_verified = EXCLUDED.last_verified,
        is_active = EXCLUDED.is_active,
        atlas_updated_at = EXCLUDED.atlas_updated_at,
        risk_score = EXCLUDED.risk_score,
        risk_tier = EXCLUDED.risk_tier,
        lighthouse_ingested_at = NOW();

    RETURN NEW;
END;
$function$;

-- function atlas.claim_pdf_extraction_job fingerprint 5d3298e7f9128260111bdc9b86aa8461
CREATE OR REPLACE FUNCTION atlas.claim_pdf_extraction_job(p_worker_id character varying)
 RETURNS TABLE(queue_id bigint, schema_name character varying, raw_record_id bigint, pdf_url character varying, download_attempts integer)
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
BEGIN
    RETURN QUERY
    WITH claimed AS (
        SELECT q.queue_id
        FROM pdf_extraction_queue q
        WHERE q.extraction_status IN ('pending','retrying')
          AND (q.next_retry_at IS NULL OR q.next_retry_at <= NOW())
        ORDER BY q.created_at
        LIMIT 1
        FOR UPDATE SKIP LOCKED
    )
    UPDATE pdf_extraction_queue q
    SET 
        extraction_status = 'downloading',
        download_attempts = q.download_attempts + 1,
        updated_at = NOW()
    FROM claimed c
    WHERE q.queue_id = c.queue_id
    RETURNING q.queue_id, q.schema_name, q.raw_record_id, q.pdf_url, q.download_attempts;
END;
$function$;

-- function atlas.complete_pdf_extraction fingerprint 716a045bf865649126ac4f93f22c814d
CREATE OR REPLACE FUNCTION atlas.complete_pdf_extraction(p_queue_id bigint, p_extracted_text text, p_extraction_method character varying, p_extraction_confidence numeric, p_page_count integer, p_clauses_found jsonb)
 RETURNS integer
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_count INT := 0;
    v_clause JSONB;
BEGIN
    -- Update queue record
    UPDATE pdf_extraction_queue
    SET 
        extraction_status = 'analyzed',
        extracted_text = p_extracted_text,
        text_hash = ENCODE(DIGEST(p_extracted_text, 'sha256'), 'hex'),
        extraction_method = p_extraction_method,
        extraction_confidence = p_extraction_confidence,
        page_count = p_page_count,
        clauses_found_count = jsonb_array_length(p_clauses_found),
        analyzed_at = NOW(),
        updated_at = NOW()
    WHERE queue_id = p_queue_id;

    -- Insert findings into contract_clauses
    FOR v_clause IN SELECT jsonb_array_elements(p_clauses_found)
    LOOP
        INSERT INTO contract_clauses (
            contract_id, source_system, queue_id, pattern_id, clause_category,
            clause_text, clause_context, severity_score, confidence_score,
            extraction_confidence, page_number, char_offset, pdf_url
        )
        SELECT
            (SELECT source_record_id FROM pdf_extraction_queue WHERE queue_id = p_queue_id),
            (SELECT schema_name FROM pdf_extraction_queue WHERE queue_id = p_queue_id),
            p_queue_id,
            v_clause->>'pattern_id',
            (SELECT category FROM clause_patterns WHERE pattern_id = v_clause->>'pattern_id'),
            v_clause->>'matched_text',
            v_clause->>'context',
            (v_clause->>'severity')::DECIMAL,
            0.85,  -- pattern match confidence
            p_extraction_confidence,
            (v_clause->>'page')::INT,
            (v_clause->>'offset')::INT,
            (SELECT pdf_url FROM pdf_extraction_queue WHERE queue_id = p_queue_id)
        ON CONFLICT (contract_id, pattern_id, char_offset) DO NOTHING;

        v_count := v_count + 1;
    END LOOP;

    RETURN v_count;
END;
$function$;

-- function atlas.compute_entity_risk_tier fingerprint 98fc747f2b6a78e472755ea39ee1ac9a
CREATE OR REPLACE FUNCTION atlas.compute_entity_risk_tier(p_entity_id character varying)
 RETURNS character varying
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_max_sev DECIMAL(3,2);
    v_signal_count INT;
BEGIN
    SELECT MAX(severity_score), COUNT(*)
    INTO v_max_sev, v_signal_count
    FROM civic_map_signals
    WHERE metadata_json->>'entity_id' = p_entity_id
;

    IF v_signal_count = 0 OR v_max_sev IS NULL THEN
        RETURN 'low';
    ELSIF v_max_sev >= 0.90 AND v_signal_count >= 5 THEN
        RETURN 'critical';
    ELSIF v_max_sev >= 0.75 OR v_signal_count >= 3 THEN
        RETURN 'high';
    ELSIF v_max_sev >= 0.60 THEN
        RETURN 'medium';
    ELSE
        RETURN 'low';
    END IF;
END;
$function$;

-- function atlas.engine_activate_discovered_schema fingerprint 17a216179a65385670f5542a425cf695
CREATE OR REPLACE FUNCTION atlas.engine_activate_discovered_schema(p_draft_id bigint, p_reviewed_by character varying, p_review_notes text)
 RETURNS TABLE(schema_name character varying, connector_id character varying, activated_at timestamp with time zone)
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_draft RECORD;
    v_queue RECORD;
    v_schema_name VARCHAR(128);
    v_connector_id VARCHAR(64);
BEGIN
    SELECT * INTO v_draft FROM atlas.inferred_schema_draft WHERE draft_id = p_draft_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Draft % not found', p_draft_id;
    END IF;

    SELECT * INTO v_queue FROM atlas.endpoint_probe_queue WHERE queue_id = v_draft.queue_id;

    v_schema_name := v_draft.draft_schema_name;
    v_connector_id := COALESCE(v_draft.draft_connector_json->>'connector_id', v_queue.platform_id || '_' || v_queue.jurisdiction);

    INSERT INTO atlas.connector_registry (
        connector_id, display_name, base_url, auth_type,
        config_template, pagination_strategy, rate_limit_rps, created_at
    )
    SELECT
        v_connector_id,
        v_queue.dataset_name,
        (SELECT domain FROM atlas.jurisdiction_domains WHERE jurisdiction = v_queue.jurisdiction AND platform_id = v_queue.platform_id LIMIT 1),
        (SELECT default_auth_type FROM atlas.discovery_platforms WHERE platform_id = v_queue.platform_id),
        '{}',
        (SELECT default_pagination_strategy FROM atlas.discovery_platforms WHERE platform_id = v_queue.platform_id),
        (SELECT rate_limit_rps FROM atlas.discovery_platforms WHERE platform_id = v_queue.platform_id),
        NOW()
    ON CONFLICT (connector_id) DO NOTHING;

    INSERT INTO atlas.schema_registry (schema_name, schema_def, created_at)
    VALUES (v_schema_name, v_draft.draft_schema_json, NOW())
    ON CONFLICT (schema_name) DO UPDATE SET
        schema_def = EXCLUDED.schema_def,
        updated_at = NOW();

    UPDATE atlas.endpoint_probe_queue
    SET probe_status = 'approved',
        reviewed_by = p_reviewed_by,
        reviewed_at = NOW(),
        review_notes = p_review_notes,
        activated_schema_name = v_schema_name,
        activated_connector_id = v_connector_id
    WHERE queue_id = v_draft.queue_id;

    UPDATE atlas.inferred_schema_draft
    SET approved_by = p_reviewed_by,
        approved_at = NOW(),
        approval_notes = p_review_notes
    WHERE draft_id = p_draft_id;

    schema_name := v_schema_name;
    connector_id := v_connector_id;
    activated_at := NOW();
    RETURN NEXT;
END;
$function$;

-- function atlas.engine_extract_entity fingerprint be71bf745f53198599412b53e0e28115
CREATE OR REPLACE FUNCTION atlas.engine_extract_entity(p_schema_name character varying, p_target_table character varying, p_source_record_id character varying, p_jurisdiction character varying, p_entity_type character varying, p_name character varying, p_address character varying, p_email character varying, p_phone character varying, p_raw_payload jsonb)
 RETURNS character varying
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_entity_id VARCHAR(128);
    v_name_hash VARCHAR(64);
    v_address_hash VARCHAR(64);
    v_normalized_name VARCHAR(512);
    v_normalized_address VARCHAR(512);
    v_normalized_phone VARCHAR(32);
    v_existing_systems JSONB;
BEGIN
    IF p_name IS NULL OR TRIM(p_name) = '' THEN
        RETURN NULL;
    END IF;

    v_normalized_name := UPPER(REGEXP_REPLACE(TRIM(p_name), '[^A-Z0-9]', '', 'g'));
    v_normalized_address := UPPER(REGEXP_REPLACE(TRIM(COALESCE(p_address, '')), '\s+', ' ', 'g'));
    v_normalized_phone := REGEXP_REPLACE(COALESCE(p_phone, ''), '[^0-9]', '', 'g');

    v_name_hash := ENCODE(extensions.digest(v_normalized_name::bytea, 'sha256'), 'hex');
    v_address_hash := CASE WHEN v_normalized_address <> ''
        THEN ENCODE(extensions.digest(v_normalized_address::bytea, 'sha256'), 'hex')
        ELSE NULL END;

    v_entity_id := ENCODE(extensions.digest(
        (v_normalized_name || COALESCE(v_address_hash, '') || p_entity_type)::bytea,
        'sha256'
    ), 'hex');

    INSERT INTO atlas.entity_registry (
        entity_id, entity_type, primary_name, canonical_address,
        canonical_address_hash, canonical_email, canonical_phone,
        first_seen_jurisdiction, source_population_id, source_population_table,
        source_systems, last_verified
    ) VALUES (
        v_entity_id, p_entity_type, p_name, p_address,
        v_address_hash, p_email, v_normalized_phone,
        p_jurisdiction, p_source_record_id, p_target_table,
        jsonb_build_array(p_schema_name), NOW()
    )
    ON CONFLICT (entity_id) DO UPDATE SET
        canonical_email = COALESCE(EXCLUDED.canonical_email, atlas.entity_registry.canonical_email),
        canonical_phone = COALESCE(EXCLUDED.canonical_phone, atlas.entity_registry.canonical_phone),
        last_verified = NOW(),
        updated_at = NOW()
    RETURNING source_systems INTO v_existing_systems;

    IF NOT v_existing_systems @> jsonb_build_array(p_schema_name) THEN
        UPDATE atlas.entity_registry
        SET source_systems = source_systems || jsonb_build_array(p_schema_name),
            jurisdiction_count = (
                SELECT COUNT(DISTINCT source_population_table)
                FROM atlas.entity_registry e2
                WHERE e2.entity_id = v_entity_id
            ),
            updated_at = NOW()
        WHERE entity_id = v_entity_id;
    END IF;

    IF p_email IS NOT NULL AND TRIM(p_email) <> '' THEN
        INSERT INTO atlas.contact_registry (
            entity_id, source_population_id, source_population_table,
            source_schema_name, contact_type, contact_value, normalized_value
        ) VALUES (
            v_entity_id, p_source_record_id, p_target_table,
            p_schema_name, 'email', TRIM(p_email), LOWER(TRIM(p_email))
        )
        ON CONFLICT (entity_id, contact_type, contact_value) DO UPDATE SET
            last_seen_at = NOW(),
            updated_at = NOW();
    END IF;

    IF v_normalized_phone <> '' THEN
        INSERT INTO atlas.contact_registry (
            entity_id, source_population_id, source_population_table,
            source_schema_name, contact_type, contact_value, normalized_value
        ) VALUES (
            v_entity_id, p_source_record_id, p_target_table,
            p_schema_name, 'phone', v_normalized_phone, v_normalized_phone
        )
        ON CONFLICT (entity_id, contact_type, contact_value) DO UPDATE SET
            last_seen_at = NOW(),
            updated_at = NOW();
    END IF;

    IF p_address IS NOT NULL AND TRIM(p_address) <> '' THEN
        INSERT INTO atlas.location_registry (
            entity_id, source_population_id, source_population_table,
            address_raw, address_normalized, address_hash, location_type
        ) VALUES (
            v_entity_id, p_source_record_id, p_target_table,
            p_address, v_normalized_address, v_address_hash, 'service_site'
        )
        ON CONFLICT (entity_id, address_hash) DO UPDATE SET
            updated_at = NOW();
    END IF;

    RETURN v_entity_id;
END;
$function$;

-- function atlas.engine_probe_platform fingerprint fc9235726f2c1290f01cdc2dd3e9948f
CREATE OR REPLACE FUNCTION atlas.engine_probe_platform(p_platform_id character varying, p_jurisdiction character varying, p_listing_response jsonb)
 RETURNS TABLE(queue_id bigint, dataset_name character varying, endpoint_url character varying, probe_status character varying)
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_platform RECORD;
    v_domain TEXT;
    v_dataset JSONB;
    v_dataset_id TEXT;
    v_dataset_name TEXT;
    v_queue_id BIGINT;
    v_metadata_url TEXT;
BEGIN
    SELECT * INTO v_platform
    FROM atlas.discovery_platforms
    WHERE platform_id = p_platform_id AND active = TRUE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Unknown or inactive platform: %', p_platform_id;
    END IF;

    SELECT domain INTO v_domain
    FROM atlas.jurisdiction_domains
    WHERE jurisdiction = p_jurisdiction
      AND platform_id = p_platform_id
      AND is_active = TRUE
    LIMIT 1;

    IF v_domain IS NULL THEN
        RAISE EXCEPTION 'No domain configured for jurisdiction % on platform %', p_jurisdiction, p_platform_id;
    END IF;

    FOR v_dataset IN
        SELECT jsonb_array_elements(p_listing_response)
    LOOP
        v_dataset_id := v_dataset->>(REPLACE(v_platform.dataset_id_path, '[]', ''));
        v_dataset_name := v_dataset->>(REPLACE(v_platform.dataset_name_path, '[]', ''));

        IF v_dataset_id IS NULL THEN
            CONTINUE;
        END IF;

        v_metadata_url := REPLACE(v_platform.metadata_endpoint_template, '{{domain}}', v_domain);
        v_metadata_url := REPLACE(v_metadata_url, '{{dataset_id}}', v_dataset_id);

        INSERT INTO atlas.endpoint_probe_queue (
            platform_id, jurisdiction, endpoint_url, dataset_name, dataset_id,
            probe_status, last_probed_at, response_sample
        ) VALUES (
            p_platform_id, p_jurisdiction, v_metadata_url,
            COALESCE(v_dataset_name, 'Untitled Dataset'), v_dataset_id,
            'schema_inferred', NOW(), v_dataset
        )
        ON CONFLICT (platform_id, jurisdiction, dataset_id)
        DO UPDATE SET
            dataset_name = EXCLUDED.dataset_name,
            last_probed_at = NOW(),
            response_sample = EXCLUDED.response_sample,
            probe_status = 'schema_inferred'
        RETURNING atlas.endpoint_probe_queue.queue_id INTO v_queue_id;

        queue_id := v_queue_id;
        dataset_name := COALESCE(v_dataset_name, 'Untitled Dataset');
        endpoint_url := v_metadata_url;
        probe_status := 'schema_inferred';

        RETURN NEXT;
    END LOOP;

    RETURN;
END;
$function$;

-- function atlas.fail_pdf_extraction fingerprint c5ef3344b56e182fe5f292b10404f797
CREATE OR REPLACE FUNCTION atlas.fail_pdf_extraction(p_queue_id bigint, p_error_message text)
 RETURNS void
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_attempts INT;
    v_max INT;
BEGIN
    SELECT download_attempts, max_attempts 
    INTO v_attempts, v_max
    FROM pdf_extraction_queue 
    WHERE queue_id = p_queue_id;

    IF v_attempts >= v_max THEN
        UPDATE pdf_extraction_queue
        SET extraction_status = 'failed',
            last_error = p_error_message,
            updated_at = NOW()
        WHERE queue_id = p_queue_id;
    ELSE
        UPDATE pdf_extraction_queue
        SET extraction_status = 'retrying',
            last_error = p_error_message,
            next_retry_at = NOW() + (v_attempts || ' minutes')::INTERVAL,
            updated_at = NOW()
        WHERE queue_id = p_queue_id;
    END IF;
END;
$function$;

-- function atlas.log_provenance fingerprint 31738eaefd2c6ad03f1bc4b9bc3b67eb
CREATE OR REPLACE FUNCTION atlas.log_provenance()
 RETURNS trigger
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
BEGIN
    INSERT INTO atlas.provenance (table_name, record_id, action, actor_id, old_data, new_data, created_at)
    VALUES (
        TG_TABLE_NAME,
        COALESCE(NEW.id, OLD.id),
        TG_OP,
        auth.uid(),
        to_jsonb(OLD),
        to_jsonb(NEW),
        now()
    );
    RETURN COALESCE(NEW, OLD);
END;
$function$;

-- function atlas.map_severity_to_enum fingerprint 0331c94a29b7e4bd32ac6d19b1841e57
CREATE OR REPLACE FUNCTION atlas.map_severity_to_enum(p_severity numeric)
 RETURNS text
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
BEGIN
    IF p_severity >= 0.90 THEN
        RETURN 'critical';
    ELSIF p_severity >= 0.80 THEN
        RETURN 'high';
    ELSIF p_severity >= 0.60 THEN
        RETURN 'medium';
    ELSE
        RETURN 'low';
    END IF;
END;
$function$;

-- function atlas.trigger_queue_bridge_v3 fingerprint e9cef7a715e165d5bac20c1495a4fa46
CREATE OR REPLACE FUNCTION atlas.trigger_queue_bridge_v3()
 RETURNS trigger
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_domain_code TEXT;
    v_location TEXT;
BEGIN
    -- Live atlas.civic_map_signals exposes:
    -- signal_id, signal_type, geography_key, severity_score,
    -- metadata_json, detected_at, confidence_score.
    -- It does NOT expose source_domain, location, or active.
    v_domain_code := COALESCE(
        NEW.metadata_json->>'source_domain',
        NEW.metadata_json->>'domain',
        'atlas'
    );

    v_location := COALESCE(
        NEW.metadata_json->>'city',
        NEW.metadata_json->>'location',
        NEW.geography_key,
        'Unknown'
    );

    INSERT INTO atlas.lighthouse_bridge_queue (
        atlas_signal_id,
        bridge_type,
        domain_code,
        payload_json,
        status
    )
    VALUES (
        NEW.signal_id,
        'signal',
        v_domain_code,
        jsonb_build_object(
            'signal_type', NEW.signal_type,
            'severity_score', NEW.severity_score,
            'confidence_score', NEW.confidence_score,
            'geography_key', NEW.geography_key,
            'source_domain', v_domain_code,
            'metadata_json', NEW.metadata_json,
            'detected_at', NEW.detected_at,
            'location', v_location
        ),
        'pending'
    );

    RETURN NEW;
END;
$function$;

-- function atlas.trigger_queue_pdf_extraction fingerprint f2f3d93581999d3ac82824092586607c
CREATE OR REPLACE FUNCTION atlas.trigger_queue_pdf_extraction()
 RETURNS trigger
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    v_schema_def JSONB;
    v_pdf_url_field TEXT;
    v_pdf_url TEXT;
    v_has_analyze BOOLEAN;
BEGIN
    -- Check if this schema has analyze phase enabled
    SELECT schema_def INTO v_schema_def
    FROM schema_registry
    WHERE schema_name = TG_TABLE_NAME;  -- raw table name matches schema name convention

    IF v_schema_def IS NULL THEN
        RETURN NEW;
    END IF;

    v_has_analyze := (v_schema_def->'analyzePhaseConfig'->>'enabled')::BOOLEAN;

    IF NOT v_has_analyze THEN
        RETURN NEW;
    END IF;

    -- Extract PDF URL from raw payload
    v_pdf_url_field := v_schema_def->'analyzePhaseConfig'->>'pdfUrlField';
    v_pdf_url := NEW.raw_payload->>v_pdf_url_field;

    IF v_pdf_url IS NULL OR v_pdf_url = '' THEN
        RETURN NEW;
    END IF;

    -- Insert into queue
    INSERT INTO pdf_extraction_queue (
        schema_name, raw_record_id, source_record_id, pdf_url, extraction_status
    ) VALUES (
        TG_TABLE_NAME,
        NEW.raw_record_id,  -- assumes raw table has this PK
        COALESCE(NEW.raw_payload->>'id', NEW.raw_payload->>'award_id', 'unknown'),
        v_pdf_url,
        'pending'
    )
    ON CONFLICT DO NOTHING;

    RETURN NEW;
END;
$function$;

-- function atlas.trigger_set_timestamp fingerprint 751639c30f9ea9cb428e071e34057c5e
CREATE OR REPLACE FUNCTION atlas.trigger_set_timestamp()
 RETURNS trigger
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$function$;

-- function public.get_connector_status fingerprint ccf734c58b3b64a748dcd64a62954817
CREATE OR REPLACE FUNCTION public.get_connector_status(connector_name text DEFAULT NULL::text)
 RETURNS TABLE(name text, active boolean, priority integer, last_run timestamp with time zone, next_run timestamp with time zone, health text, records_last_7d bigint)
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
BEGIN
    RETURN QUERY
    SELECT
        c.name::TEXT,
        c.active,
        c.priority,
        c.last_run_at,
        c.next_run_at,
        CASE
            WHEN NOT c.active THEN 'disabled'
            WHEN c.last_run_at IS NULL THEN 'never_run'
            WHEN c.last_run_at < NOW() - INTERVAL '7 days' THEN 'stale'
            ELSE 'healthy'
        END::TEXT,
        COALESCE(
            (SELECT SUM(j.records_inserted) 
             FROM ingest_jobs j 
             WHERE j.connector_id = c.id 
               AND j.started_at > NOW() - INTERVAL '7 days'),
            0::BIGINT
        )
    FROM connector_registry c
    WHERE connector_name IS NULL OR c.name = connector_name
    ORDER BY c.priority, c.name;
END;
$function$;

-- function public.trigger_connector_run fingerprint 5b4a2b775cb6764f9c6ec5a19157b7ee
CREATE OR REPLACE FUNCTION public.trigger_connector_run(connector_name text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
DECLARE
    result JSONB;
BEGIN
    SELECT jsonb_build_object(
        'connector', connector_name,
        'status', 'queued',
        'message', 'Use HTTP POST to /functions/v1/atlas-engine with {"connector": "' || connector_name || '"}'
    ) INTO result;
    RETURN result;
END;
$function$;

-- function public.verify_atlas_tables fingerprint 2559c76eba4b8a4c6d74731d73b60cf6
CREATE OR REPLACE FUNCTION public.verify_atlas_tables()
 RETURNS TABLE(table_name text, row_count bigint)
 LANGUAGE plpgsql
 SET search_path TO 'pg_catalog', 'public', 'atlas'
AS $function$
BEGIN
    RETURN QUERY
    SELECT 'jurisdictions'::TEXT, COUNT(*)::BIGINT FROM jurisdictions
    UNION ALL SELECT 'schema_registry', COUNT(*) FROM schema_registry
    UNION ALL SELECT 'connector_registry', COUNT(*) FROM connector_registry
    UNION ALL SELECT 'raw_records', COUNT(*) FROM raw_records
    UNION ALL SELECT 'ingest_jobs', COUNT(*) FROM ingest_jobs
    UNION ALL SELECT 'statutes', COUNT(*) FROM statutes
    UNION ALL SELECT 'case_law', COUNT(*) FROM case_law
    UNION ALL SELECT 'entity_registry', COUNT(*) FROM entity_registry
    UNION ALL SELECT 'civic_map_signals', COUNT(*) FROM civic_map_signals;
END;
$function$;

-- ===== 18 public views =====

-- view public.benefits_wa fingerprint 753cf1ed0d0affdb5b97713ab0c7fe82
CREATE OR REPLACE VIEW public.benefits_wa WITH (security_invoker=true) AS
 SELECT office_id AS id,
    office_name AS name,
    program_type AS program_name,
    address_raw AS address,
    city,
    state,
    latitude,
    longitude,
    phone,
    hours,
    created_at
   FROM atlas.benefits_offices;

-- view public.canonical_agency_authority fingerprint b3461bc90e4728f0c7886520787a58af
CREATE OR REPLACE VIEW public.canonical_agency_authority WITH (security_invoker=true) AS
 SELECT COALESCE(arc.agency_id, lower(replace(am.agency_name, ' '::text, '_'::text))) AS agency_id,
    COALESCE(arc.canonical_name, am.agency_name) AS canonical_name,
    COALESCE(arc.aliases, '[]'::jsonb) AS aliases,
    arc.jurisdiction_id,
    COALESCE(arc.domains, '[]'::jsonb) AS domains,
        CASE
            WHEN arc.agency_id IS NOT NULL THEN 'agency_registry_canonical'::text
            ELSE 'agency_metrics'::text
        END AS authority_source
   FROM agency_metrics am
     FULL JOIN agency_registry_canonical arc ON lower(am.agency_name) = lower(arc.canonical_name);

-- view public.canonical_jurisdiction_authority fingerprint f283487703958e406074b8351ab02d33
CREATE OR REPLACE VIEW public.canonical_jurisdiction_authority WITH (security_invoker=true) AS
 SELECT COALESCE(jr.jurisdiction_id, lower(j.geo_id)) AS jurisdiction_id,
    COALESCE(jr.canonical_name, j.geo_name) AS canonical_name,
    COALESCE(jr.abbreviation, j.geo_id) AS abbreviation,
    COALESCE(jr.jurisdiction_type, j.geo_type) AS jurisdiction_type,
    COALESCE(jr.aliases, '[]'::jsonb) AS aliases,
    COALESCE(jr.active_status, true) AS active_status,
        CASE
            WHEN jr.jurisdiction_id IS NOT NULL THEN 'jurisdictions_registry'::text
            ELSE 'jurisdictions'::text
        END AS authority_source
   FROM jurisdictions j
     FULL JOIN jurisdictions_registry jr ON lower(j.geo_id) = lower(jr.abbreviation);

-- view public.food_banks fingerprint d125df454c74f363384f5ab5da20735b
CREATE OR REPLACE VIEW public.food_banks WITH (security_invoker=true) AS
 SELECT pantry_id AS id,
    pantry_name AS name,
    address_raw AS address,
    city,
    state,
    latitude,
    longitude,
    phone,
    hours,
    created_at
   FROM atlas.food_banks;

-- view public.nonprofits_wa fingerprint dd0df2923fcf25064d00b5d10e6b0807
CREATE OR REPLACE VIEW public.nonprofits_wa WITH (security_invoker=true) AS
 SELECT ein AS id,
    organization_name AS name,
    organization_name,
    address_raw AS address,
    city,
    state,
    NULL::numeric AS latitude,
    NULL::numeric AS longitude,
    phone,
    created_at
   FROM atlas.nonprofit_registry;

-- view public.v_atlas_data_freshness fingerprint f8c57c65f8fc1c49ecf9bf2f497ccdbe
CREATE OR REPLACE VIEW public.v_atlas_data_freshness WITH (security_invoker=true) AS
 SELECT 'statutes'::text AS table_name,
    count(*) AS total_records,
    max(statutes.updated_at) AS last_update,
    min(statutes.updated_at) AS oldest_record,
    count(*) FILTER (WHERE statutes.updated_at > (now() - '24:00:00'::interval)) AS records_last_24h,
    count(*) FILTER (WHERE statutes.updated_at > (now() - '7 days'::interval)) AS records_last_7d
   FROM statutes
UNION ALL
 SELECT 'case_law'::text AS table_name,
    count(*) AS total_records,
    max(case_law.updated_at) AS last_update,
    min(case_law.updated_at) AS oldest_record,
    count(*) FILTER (WHERE case_law.updated_at > (now() - '24:00:00'::interval)) AS records_last_24h,
    count(*) FILTER (WHERE case_law.updated_at > (now() - '7 days'::interval)) AS records_last_7d
   FROM case_law
UNION ALL
 SELECT 'entity_registry'::text AS table_name,
    count(*) AS total_records,
    max(entity_registry.created_at) AS last_update,
    min(entity_registry.created_at) AS oldest_record,
    count(*) FILTER (WHERE entity_registry.created_at > (now() - '24:00:00'::interval)) AS records_last_24h,
    count(*) FILTER (WHERE entity_registry.created_at > (now() - '7 days'::interval)) AS records_last_7d
   FROM entity_registry
UNION ALL
 SELECT 'civic_map_signals'::text AS table_name,
    count(*) AS total_records,
    max(civic_map_signals.detected_at) AS last_update,
    min(civic_map_signals.detected_at) AS oldest_record,
    count(*) FILTER (WHERE civic_map_signals.detected_at > (now() - '24:00:00'::interval)) AS records_last_24h,
    count(*) FILTER (WHERE civic_map_signals.detected_at > (now() - '7 days'::interval)) AS records_last_7d
   FROM civic_map_signals;

-- view public.v_atlas_error_summary fingerprint 6f3c17bf9baa0af0031b0a2d157fb681
CREATE OR REPLACE VIEW public.v_atlas_error_summary WITH (security_invoker=true) AS
 SELECT c.name AS connector,
    j.status,
    j.records_failed,
    j.error_log ->> 'fatal'::text AS fatal_error,
    j.started_at,
    j.completed_at
   FROM ingest_jobs j
     JOIN connector_registry c ON j.connector_id = c.id
  WHERE j.started_at > (now() - '24:00:00'::interval) AND (j.status::text = 'failed'::text OR j.status::text = 'partial'::text OR j.records_failed > 0)
  ORDER BY j.started_at DESC;

-- view public.v_atlas_health_dashboard fingerprint 0a24e0e2b8cb011806fbbe6a93b84a52
CREATE OR REPLACE VIEW public.v_atlas_health_dashboard WITH (security_invoker=true) AS
 SELECT c.name AS connector_name,
    s.name AS schema_name,
    s.target_table,
    c.auth_type,
        CASE
            WHEN (c.auth_config ->> 'env_var'::text) IS NOT NULL THEN c.auth_config ->> 'env_var'::text
            ELSE NULL::text
        END AS required_secret,
    c.active,
    c.last_run_at,
    c.next_run_at,
    j.status AS last_job_status,
    j.records_fetched AS last_fetched,
    j.records_inserted AS last_inserted,
    j.records_failed AS last_failed,
    j.completed_at AS last_completed,
        CASE
            WHEN NOT c.active THEN 'disabled'::text
            WHEN c.last_run_at IS NULL THEN 'never_run'::text
            WHEN j.status::text = 'failed'::text THEN 'failed'::text
            WHEN j.status::text = 'partial'::text THEN 'partial_failure'::text
            WHEN j.completed_at < (now() - '7 days'::interval) THEN 'stale'::text
            WHEN j.records_failed > 0 THEN 'degraded'::text
            ELSE 'healthy'::text
        END AS health_status,
    EXTRACT(epoch FROM now() - c.last_run_at) / 3600::numeric AS hours_since_last_run
   FROM connector_registry c
     LEFT JOIN schema_registry s ON c.schema_id = s.id
     LEFT JOIN LATERAL ( SELECT ingest_jobs.id,
            ingest_jobs.connector_id,
            ingest_jobs.schema_id,
            ingest_jobs.status,
            ingest_jobs.started_at,
            ingest_jobs.completed_at,
            ingest_jobs.records_fetched,
            ingest_jobs.records_inserted,
            ingest_jobs.records_updated,
            ingest_jobs.records_failed,
            ingest_jobs.records_deduplicated,
            ingest_jobs.next_cursor,
            ingest_jobs.error_log,
            ingest_jobs.metadata
           FROM ingest_jobs
          WHERE ingest_jobs.connector_id = c.id
          ORDER BY ingest_jobs.started_at DESC
         LIMIT 1) j ON true
  ORDER BY c.name;

-- view public.v_atlas_jurisdiction_coverage fingerprint 6b4e0e5e144f919bc3b1979577484849
CREATE OR REPLACE VIEW public.v_atlas_jurisdiction_coverage WITH (security_invoker=true) AS
 SELECT j.geo_name AS jurisdiction,
    j.geo_type AS type,
    j.state_fips,
    count(DISTINCT s.id) AS statutes_count,
    count(DISTINCT cl.id) AS case_law_count,
    count(DISTINCT r.id) AS resources_count,
        CASE
            WHEN count(DISTINCT s.id) > 0 AND count(DISTINCT cl.id) > 0 THEN 'full'::text
            WHEN count(DISTINCT s.id) > 0 OR count(DISTINCT cl.id) > 0 THEN 'partial'::text
            ELSE 'none'::text
        END AS coverage_status
   FROM jurisdictions j
     LEFT JOIN statutes s ON s.jurisdiction_id = j.id
     LEFT JOIN case_law cl ON cl.jurisdiction_id = j.id
     LEFT JOIN civic_map_resources r ON r.state = j.state_fips
  GROUP BY j.id, j.geo_name, j.geo_type, j.state_fips
  ORDER BY j.geo_type, j.geo_name;

-- view public.v_atlas_processing_queue fingerprint 52c0409a0d47c59436ae926b5fdde53d
CREATE OR REPLACE VIEW public.v_atlas_processing_queue WITH (security_invoker=true) AS
 SELECT c.name AS connector,
    rr.process_status,
    count(*) AS record_count,
    min(rr.fetch_timestamp) AS oldest_record,
    max(rr.fetch_timestamp) AS newest_record
   FROM raw_records rr
     JOIN connector_registry c ON rr.connector_id = c.id
  GROUP BY c.name, rr.process_status
  ORDER BY c.name, rr.process_status;

-- view public.v_atlas_secrets_checklist fingerprint 11482d233ef6e2ea10368d6c1e2992c2
CREATE OR REPLACE VIEW public.v_atlas_secrets_checklist WITH (security_invoker=true) AS
 SELECT DISTINCT auth_config ->> 'env_var'::text AS secret_name,
    name AS source_name,
    auth_type,
        CASE
            WHEN active AND last_run_at IS NOT NULL THEN 'live'::text
            WHEN active AND last_run_at IS NULL THEN 'configured'::text
            WHEN NOT active THEN 'not_started'::text
            ELSE NULL::text
        END AS status,
    api_base_url AS base_url
   FROM connector_registry c
  WHERE (auth_config ->> 'env_var'::text) IS NOT NULL
  ORDER BY (auth_config ->> 'env_var'::text);

-- view public.v_atlas_source_inventory fingerprint f40a0ab841c5972a4e412701f00e45ec
CREATE OR REPLACE VIEW public.v_atlas_source_inventory WITH (security_invoker=true) AS
 SELECT c.id AS connector_id,
    c.name AS source_name,
    s.name AS schema_name,
    s.target_table,
    c.adapter_class,
    c.auth_type,
    c.auth_config ->> 'env_var'::text AS required_secret_name,
    c.api_base_url AS base_url,
    c.rate_limit_rpm,
    c.pagination_type,
    c.schedule_cron AS refresh_cadence,
    c.jurisdiction_filter,
        CASE
            WHEN c.active AND c.last_run_at IS NOT NULL THEN 'live'::text
            WHEN c.active AND c.last_run_at IS NULL THEN 'configured'::text
            WHEN NOT c.active THEN 'not_started'::text
            ELSE NULL::text
        END AS connector_status,
    c.active AS is_active,
    s.validation_rules ->> 'required'::text AS required_fields,
    s.field_mappings ->> 'external_id'::text AS external_id_field
   FROM connector_registry c
     LEFT JOIN schema_registry s ON c.schema_id = s.id
  ORDER BY (
        CASE c.auth_type
            WHEN 'api_key'::text THEN 1
            WHEN 'bearer'::text THEN 2
            WHEN 'oauth'::text THEN 3
            WHEN 'none'::text THEN 4
            ELSE NULL::integer
        END), c.name;

-- view public.v_blockers fingerprint 95736b3cdd077ea1a09a085da82833d0
CREATE OR REPLACE VIEW public.v_blockers WITH (security_invoker=true) AS
 SELECT food_banks.pantry_id AS id,
    food_banks.pantry_name AS name,
    'food_bank'::text AS record_type,
        CASE
            WHEN food_banks.hours IS NULL OR food_banks.hours::text = ''::text THEN 'Missing hours'::text
            ELSE NULL::text
        END AS blocker_1,
        CASE
            WHEN food_banks.phone IS NULL OR food_banks.phone::text = ''::text THEN 'Missing phone'::text
            ELSE NULL::text
        END AS blocker_2,
        CASE
            WHEN food_banks.address_raw IS NULL OR food_banks.address_raw::text = ''::text THEN 'Missing address'::text
            ELSE NULL::text
        END AS blocker_3,
        CASE
            WHEN food_banks.latitude IS NULL OR food_banks.longitude IS NULL THEN 'Missing coordinates'::text
            ELSE NULL::text
        END AS blocker_4
   FROM atlas.food_banks
UNION ALL
 SELECT benefits_offices.office_id AS id,
    COALESCE(benefits_offices.office_name, benefits_offices.program_type) AS name,
    'benefits'::text AS record_type,
    NULL::text AS blocker_1,
        CASE
            WHEN benefits_offices.phone IS NULL OR benefits_offices.phone::text = ''::text THEN 'Missing phone'::text
            ELSE NULL::text
        END AS blocker_2,
        CASE
            WHEN benefits_offices.address_raw IS NULL OR benefits_offices.address_raw::text = ''::text THEN 'Missing address'::text
            ELSE NULL::text
        END AS blocker_3,
        CASE
            WHEN benefits_offices.latitude IS NULL OR benefits_offices.longitude IS NULL THEN 'Missing coordinates'::text
            ELSE NULL::text
        END AS blocker_4
   FROM atlas.benefits_offices
UNION ALL
 SELECT nonprofit_registry.ein AS id,
    nonprofit_registry.organization_name AS name,
    'nonprofit'::text AS record_type,
    NULL::text AS blocker_1,
        CASE
            WHEN nonprofit_registry.phone IS NULL OR nonprofit_registry.phone::text = ''::text THEN 'Missing phone'::text
            ELSE NULL::text
        END AS blocker_2,
        CASE
            WHEN nonprofit_registry.address_raw IS NULL OR nonprofit_registry.address_raw::text = ''::text THEN 'Missing address'::text
            ELSE NULL::text
        END AS blocker_3,
    'Missing coordinates'::text AS blocker_4
   FROM atlas.nonprofit_registry;

-- view public.v_bridge_operational_status fingerprint 49b3c4cdaae95efebef9725629705829
CREATE OR REPLACE VIEW public.v_bridge_operational_status WITH (security_invoker=true) AS
 SELECT total_queue_rows,
    pending_count,
    processing_count,
    retrying_count,
    completed_count,
    failed_count,
    oldest_pending_or_retrying_at,
    last_completed_at,
    last_processed_at
   FROM atlas.v_bridge_operational_status;

-- view public.v_civic_map_signals_production fingerprint faa2d486c152f2edd09d63e5cf640512
CREATE OR REPLACE VIEW public.v_civic_map_signals_production WITH (security_invoker=true) AS
 SELECT signal_id,
    signal_type,
    geography_key,
    severity_score,
    metadata_json,
    source_table,
    source_record_id,
    detected_at,
    created_at,
    source_connector_id,
    raw_record_id,
    statute_id,
    entity_ids,
    jurisdiction_raw_value,
    jurisdiction_id,
    source_url,
    confidence_score,
    severity,
    signal_status,
    evidence_payload,
    generation_method,
    rule_id,
    rule_version,
    provenance_metadata,
    signal_dedup_key,
    record_origin,
    verification_status,
    exclude_from_production,
    quarantine_reason
   FROM atlas.civic_map_signals
  WHERE generation_method = 'deterministic_rule'::text AND verification_status = 'verified'::text AND exclude_from_production = false AND source_connector_id IS NOT NULL AND raw_record_id IS NOT NULL AND statute_id IS NOT NULL AND source_url IS NOT NULL;

-- view public.v_judicial_map_signals_production fingerprint cd70f7da65b02c4ad1ebbd28f71d58fa
CREATE OR REPLACE VIEW public.v_judicial_map_signals_production WITH (security_invoker=true) AS
 SELECT signal_id,
    signal_type,
    geography_key,
    severity_score,
    metadata_json,
    source_table,
    source_record_id,
    detected_at,
    created_at,
    source_connector_id,
    raw_record_id,
    source_record_id::uuid AS case_law_id,
    entity_ids,
    jurisdiction_raw_value,
    jurisdiction_id,
    source_url,
    confidence_score,
    severity,
    signal_status,
    evidence_payload,
    generation_method,
    rule_id,
    rule_version,
    provenance_metadata,
    signal_dedup_key,
    record_origin,
    verification_status,
    exclude_from_production,
    quarantine_reason
   FROM atlas.civic_map_signals
  WHERE generation_method = 'deterministic_rule'::text AND verification_status = 'verified'::text AND exclude_from_production = false AND source_connector_id = '41bd1e84-021c-448c-9683-13c35955eefc'::uuid AND raw_record_id IS NOT NULL AND source_table::text = 'case_law'::text AND source_record_id IS NOT NULL AND source_url IS NOT NULL AND signal_status = 'active'::text AND record_origin = 'live_api'::text;

-- view public.v_unified_civic_infrastructure fingerprint 39be72f51c82ec7a6f17f42ca5801a74
CREATE OR REPLACE VIEW public.v_unified_civic_infrastructure WITH (security_invoker=true) AS
 SELECT id::text AS unified_id,
    canonical_resource_id,
    organization_name AS resource_name,
    organization_type,
    jurisdiction,
    domains,
    website,
    phone,
    office_address,
    filing_process,
    filing_deadline,
    statutory_authority,
    verification_status,
    created_at
   FROM civic_infrastructure_nodes;

-- view public.workflow_overlay_view fingerprint a725fad930a1032b398e48cfeffc6649
CREATE OR REPLACE VIEW public.workflow_overlay_view WITH (security_invoker=true) AS
 SELECT w.workflow_id,
    w.workflow_category,
    j.jurisdiction_id,
    j.canonical_name AS jurisdiction_name,
    w.trigger_conditions,
    w.escalation_paths
   FROM workflow_registry w
     CROSS JOIN jurisdictions_registry j
  WHERE j.active_status = true;

-- ===== 4 public views changed again on December 24, as they were just before =====

-- view public.civic_map_signals fingerprint 2a85582d59be56f60400fe5090bf09b8
CREATE OR REPLACE VIEW public.civic_map_signals WITH (security_invoker=true) AS
 SELECT signal_id::text AS id,
    signal_type,
    metadata_json ->> 'city'::text AS location,
    geography_key,
    severity_score AS score,
        CASE
            WHEN severity_score >= 0.8 THEN 'High'::text
            WHEN severity_score >= 0.5 THEN 'Medium'::text
            ELSE 'Low'::text
        END AS severity,
    NULL::numeric AS latitude,
    NULL::numeric AS longitude,
    NULL::text AS case_id,
    metadata_json ->> 'description'::text AS description,
    metadata_json,
    source_table,
    source_record_id,
    detected_at,
    created_at
   FROM atlas.civic_map_signals;

-- view public.entity_registry fingerprint f64bb21145aa8e3c282520cef869c847
CREATE OR REPLACE VIEW public.entity_registry WITH (security_invoker=true) AS
 SELECT entity_id AS id,
    primary_name AS name,
    entity_type,
    canonical_address AS address,
    canonical_phone AS phone,
    first_seen_jurisdiction AS city,
    NULL::numeric AS latitude,
    NULL::numeric AS longitude,
    is_active,
    created_at
   FROM atlas.entity_registry;

-- view public.v_case_detail fingerprint bc18d3c76db951e5ce143e23e4b94329
CREATE OR REPLACE VIEW public.v_case_detail WITH (security_invoker=true) AS
 SELECT source_table AS case_id,
    count(*) AS signal_count,
    avg(severity_score) AS avg_score,
    max(
        CASE
            WHEN severity_score >= 0.8 THEN 'High'::text
            WHEN severity_score >= 0.5 THEN 'Medium'::text
            ELSE 'Low'::text
        END) AS max_severity,
    min(created_at) AS first_detected,
    max(created_at) AS last_detected,
    array_agg(DISTINCT COALESCE(metadata_json ->> 'city'::text, 'Unknown'::text)) AS locations
   FROM atlas.civic_map_signals
  GROUP BY source_table;

-- view public.v_civicmap_pins fingerprint 5088532542fe414ed7696329183977ac
CREATE OR REPLACE VIEW public.v_civicmap_pins WITH (security_invoker=true) AS
 SELECT food_banks.pantry_id AS id,
    food_banks.pantry_name AS name,
    food_banks.address_raw AS address,
    food_banks.city,
    food_banks.state,
    food_banks.latitude,
    food_banks.longitude,
    food_banks.phone,
    food_banks.hours,
    'food_bank'::text AS pin_type,
    NULL::text AS severity,
    NULL::text AS signal_type,
    food_banks.created_at
   FROM atlas.food_banks
  WHERE food_banks.latitude IS NOT NULL AND food_banks.longitude IS NOT NULL
UNION ALL
 SELECT benefits_offices.office_id AS id,
    COALESCE(benefits_offices.office_name, benefits_offices.program_type, 'Benefit Program'::character varying) AS name,
    benefits_offices.address_raw AS address,
    benefits_offices.city,
    benefits_offices.state,
    benefits_offices.latitude,
    benefits_offices.longitude,
    benefits_offices.phone,
    benefits_offices.hours,
    'benefits'::text AS pin_type,
    NULL::text AS severity,
    NULL::text AS signal_type,
    benefits_offices.created_at
   FROM atlas.benefits_offices
  WHERE benefits_offices.latitude IS NOT NULL AND benefits_offices.longitude IS NOT NULL
UNION ALL
 SELECT nonprofit_registry.ein AS id,
    COALESCE(nonprofit_registry.organization_name, 'Nonprofit'::character varying) AS name,
    nonprofit_registry.address_raw AS address,
    nonprofit_registry.city,
    nonprofit_registry.state,
    NULL::numeric AS latitude,
    NULL::numeric AS longitude,
    nonprofit_registry.phone,
    NULL::text AS hours,
    'nonprofit'::text AS pin_type,
    NULL::text AS severity,
    NULL::text AS signal_type,
    nonprofit_registry.created_at
   FROM atlas.nonprofit_registry
UNION ALL
 SELECT civic_map_signals.signal_id::text AS id,
    COALESCE(civic_map_signals.metadata_json ->> 'city'::text, 'Gap Cluster'::text) AS name,
    NULL::text AS address,
    civic_map_signals.metadata_json ->> 'city'::text AS city,
    NULL::text AS state,
    NULL::numeric AS latitude,
    NULL::numeric AS longitude,
    NULL::text AS phone,
    NULL::text AS hours,
    'signal'::text AS pin_type,
        CASE
            WHEN civic_map_signals.severity_score >= 0.8 THEN 'High'::text
            WHEN civic_map_signals.severity_score >= 0.5 THEN 'Medium'::text
            ELSE 'Low'::text
        END AS severity,
    civic_map_signals.signal_type,
    civic_map_signals.created_at
   FROM atlas.civic_map_signals;
