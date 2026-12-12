CREATE OR REPLACE PACKAGE hp_publication_api AUTHID DEFINER AS
 PROCEDURE publish_review(p_review VARCHAR2,p_version NUMBER,p_actor VARCHAR2,p_source_sha VARCHAR2,p_evidence_sha VARCHAR2,p_id OUT VARCHAR2);
 PROCEDURE request_withdrawal(p_publication VARCHAR2,p_actor VARCHAR2,p_rationale CLOB,p_id OUT VARCHAR2);
 PROCEDURE decide_withdrawal(p_request VARCHAR2,p_version NUMBER,p_actor VARCHAR2,p_approve NUMBER,p_rationale CLOB);
END;
/
CREATE OR REPLACE PACKAGE BODY hp_publication_api AS
 PROCEDURE reviewer(p_actor VARCHAR2) IS n NUMBER;
 BEGIN
  SELECT COUNT(*) INTO n FROM hp_account a JOIN hp_mfa m ON m.account_id=a.id
  WHERE a.id=p_actor AND a.disabled=0 AND a.role IN('admin','reviewer') AND m.enabled=1;
  IF n<>1 THEN RAISE_APPLICATION_ERROR(-20101,'Revisore con MFA attiva richiesto'); END IF;
 END;
 PROCEDURE notify(p_event VARCHAR2,p_publication VARCHAR2,p_kind VARCHAR2) IS
 BEGIN
  INSERT INTO hp_notification(id,account_id,event_id,title,body)
  SELECT LOWER(RAWTOHEX(SYS_GUID())),a.id,p_event,
   CASE WHEN p_kind='published' THEN 'Nuova pubblicazione regolatoria' ELSE 'Ritiro di una pubblicazione regolatoria' END,
   'Un elemento che segui ha una nuova versione. Apri la modifica per consultare fonte, efficacia e cronologia.'
  FROM hp_account a WHERE a.disabled=0 AND EXISTS(
   SELECT 1 FROM hp_saved s JOIN hp_publication p ON p.id=p_publication
   WHERE s.account_id=a.id AND s.kind='alert'
    AND JSON_VALUE(s.payload,'$.filter_version' RETURNING NUMBER DEFAULT 0 ON ERROR)=1
    AND (JSON_VALUE(s.payload,'$.structure') IS NOT NULL OR JSON_VALUE(s.payload,'$.principle_id' RETURNING NUMBER NULL ON ERROR) IS NOT NULL)
    AND (JSON_VALUE(s.payload,'$.structure') IS NULL OR JSON_VALUE(s.payload,'$.structure')=p.structure_code)
    AND (JSON_VALUE(s.payload,'$.principle_id' RETURNING NUMBER NULL ON ERROR) IS NULL OR JSON_VALUE(s.payload,'$.principle_id' RETURNING NUMBER NULL ON ERROR)=p.principle_id));
 END;
 PROCEDURE evidence_field(p_review VARCHAR2,p_field VARCHAR2,p_value VARCHAR2,p_author VARCHAR2,p_hash VARCHAR2,p_source VARCHAR2,p_act NUMBER) IS n NUMBER;
 BEGIN
  SELECT COUNT(*) INTO n FROM hp_review_evidence e WHERE e.review_id=p_review AND e.field_name=p_field
   AND e.verified_by=p_author AND e.proposal_sha256=p_hash AND e.source_sha256=p_source AND e.source_act_id=p_act
   AND JSON_VALUE(e.value_json,'$.value' RETURNING VARCHAR2(1000))=p_value
   AND DBMS_LOB.GETLENGTH(e.quotation)>=5 AND DBMS_LOB.GETLENGTH(e.explanation)>=20;
  IF n<>1 THEN RAISE_APPLICATION_ERROR(-20103,'Riscontro del campo non coerente'); END IF;
 END;
 PROCEDURE publish_review(p_review VARCHAR2,p_version NUMBER,p_actor VARCHAR2,p_source_sha VARCHAR2,p_evidence_sha VARCHAR2,p_id OUT VARCHAR2) IS
  r hp_review%ROWTYPE; a hp_review_attestation%ROWTYPE; n NUMBER; rev NUMBER;
  v_structure VARCHAR2(100);v_principle NUMBER;v_indication VARCHAR2(100);v_act NUMBER;
  v_operation VARCHAR2(8);v_starts DATE;v_ends DATE;v_target NUMBER;v_auth NUMBER;
  target_row hp_effective_authorization%ROWTYPE;event_id VARCHAR2(32);
 BEGIN
  SAVEPOINT hp_publish_call;
  reviewer(p_actor);
  SELECT revision INTO rev FROM hp_publication_clock WHERE id=1 FOR UPDATE;
  SELECT * INTO r FROM hp_review WHERE id=p_review FOR UPDATE;
  IF p_version IS NULL OR r.version<>p_version OR r.state<>'approved' THEN RAISE_APPLICATION_ERROR(-20102,'Versione approvata richiesta');END IF;
  SELECT * INTO a FROM hp_review_attestation WHERE review_id=p_review;
  IF p_source_sha IS NULL OR p_evidence_sha IS NULL OR a.reviewer_id<>p_actor OR r.approved_by<>p_actor OR r.author_id=p_actor OR a.reviewed_version<>r.version-1
    OR a.decision<>'approved' OR a.source_sha256<>p_source_sha OR a.evidence_sha256<>p_evidence_sha THEN
   RAISE_APPLICATION_ERROR(-20103,'Attestazione non coerente');END IF;
  reviewer(r.author_id);
  SELECT COUNT(*) INTO n FROM dual WHERE r.proposal IS JSON WITH UNIQUE KEYS
   AND a.proposal_snapshot IS JSON WITH UNIQUE KEYS AND JSON_EQUAL(r.proposal,a.proposal_snapshot ERROR ON ERROR);
  IF n<>1 THEN RAISE_APPLICATION_ERROR(-20103,'Proposta diversa da quella approvata');END IF;
  SELECT COUNT(*) INTO n FROM hp_publication WHERE review_id=p_review;
  IF n=1 THEN SELECT id INTO p_id FROM hp_publication WHERE review_id=p_review;RETURN;END IF;
  SELECT JSON_VALUE(r.proposal,'$.structure'),JSON_VALUE(r.proposal,'$.principle_id' RETURNING NUMBER ERROR ON ERROR),
   JSON_VALUE(r.proposal,'$.indication'),JSON_VALUE(r.proposal,'$.source_act_id' RETURNING NUMBER ERROR ON ERROR),
   JSON_VALUE(r.proposal,'$.operation'),TO_DATE(JSON_VALUE(r.proposal,'$.starts'),'FXYYYY-MM-DD'),
   TO_DATE(JSON_VALUE(r.proposal,'$.ends'),'FXYYYY-MM-DD'),JSON_VALUE(r.proposal,'$.target_authorization_id' RETURNING NUMBER ERROR ON ERROR NULL ON EMPTY)
   INTO v_structure,v_principle,v_indication,v_act,v_operation,v_starts,v_ends,v_target FROM dual;
  IF v_starts IS NULL OR v_operation IS NULL OR v_operation NOT IN('add','close') OR (v_ends IS NOT NULL AND v_ends<v_starts)
    OR (v_operation='add' AND v_target IS NOT NULL) OR (v_operation='close' AND (v_target IS NULL OR v_ends IS NOT NULL)) THEN
   RAISE_APPLICATION_ERROR(-20105,'Proposta temporale non valida');END IF;
  SELECT COUNT(*) INTO n FROM struttura s JOIN indicazione i ON i.codice=v_indication AND i.principio_id=v_principle
   JOIN atto t ON t.id=v_act AND t.file_origine IS NOT NULL WHERE s.codice=v_structure;
  IF n<>1 THEN RAISE_APPLICATION_ERROR(-20105,'Riferimenti non validi');END IF;
  evidence_field(p_review,'structure',v_structure,r.author_id,a.proposal_sha256,p_source_sha,v_act);
  evidence_field(p_review,'principle_id',TO_CHAR(v_principle,'TM9'),r.author_id,a.proposal_sha256,p_source_sha,v_act);
  evidence_field(p_review,'indication',v_indication,r.author_id,a.proposal_sha256,p_source_sha,v_act);
  evidence_field(p_review,'starts',TO_CHAR(v_starts,'YYYY-MM-DD'),r.author_id,a.proposal_sha256,p_source_sha,v_act);
  evidence_field(p_review,'operation',v_operation,r.author_id,a.proposal_sha256,p_source_sha,v_act);
  IF v_ends IS NOT NULL THEN evidence_field(p_review,'ends',TO_CHAR(v_ends,'YYYY-MM-DD'),r.author_id,a.proposal_sha256,p_source_sha,v_act);END IF;
  IF v_operation='add' THEN
   SELECT COUNT(*) INTO n FROM hp_effective_authorization x WHERE x.struttura_codice=v_structure
    AND x.principio_id=v_principle AND x.indicazione_codice=v_indication
    AND (x.data_fine IS NULL OR x.data_fine>=v_starts) AND (v_ends IS NULL OR x.data_inizio<=v_ends);
   IF n>0 THEN RAISE_APPLICATION_ERROR(-20104,'Intervallo sovrapposto');END IF;
   v_auth:=hp_authorization_id.NEXTVAL;
   SELECT COUNT(*) INTO n FROM autorizzazione WHERE id=v_auth;
   IF n>0 THEN RAISE_APPLICATION_ERROR(-20104,'Collisione identificativo autorizzazione');END IF;
  ELSE
   evidence_field(p_review,'target_authorization_id',TO_CHAR(v_target,'TM9'),r.author_id,a.proposal_sha256,p_source_sha,v_act);
   SELECT * INTO target_row FROM hp_effective_authorization WHERE id=v_target AND struttura_codice=v_structure
    AND principio_id=v_principle AND indicazione_codice=v_indication;
   IF target_row.data_inizio>=v_starts OR (target_row.data_fine IS NOT NULL AND target_row.data_fine<v_starts) THEN
    RAISE_APPLICATION_ERROR(-20104,'Chiusura non applicabile');END IF;
  END IF;
  p_id:=LOWER(RAWTOHEX(SYS_GUID()));event_id:=LOWER(RAWTOHEX(SYS_GUID()));rev:=rev+1;
  INSERT INTO hp_publication(id,review_id,revision,review_version,proposal_snapshot,proposal_sha256,evidence_sha256,source_sha256,actor_id,
   operation,authorization_id,target_authorization_id,structure_code,principle_id,indication_code,source_act_id,starts,ends)
  VALUES(p_id,p_review,rev,r.version,r.proposal,a.proposal_sha256,a.evidence_sha256,p_source_sha,p_actor,
   v_operation,v_auth,v_target,v_structure,v_principle,v_indication,v_act,v_starts,v_ends);
  INSERT INTO hp_publication_event(id,publication_id,revision,kind,actor_id) VALUES(event_id,p_id,rev,'published',p_actor);
  notify(event_id,p_id,'published');
  UPDATE hp_publication_clock SET revision=rev WHERE id=1;
  INSERT INTO hp_audit(id,actor_id,action,resource_key,detail) VALUES(LOWER(RAWTOHEX(SYS_GUID())),p_actor,'publication.publish',p_id,'version='||rev);
 EXCEPTION WHEN OTHERS THEN ROLLBACK TO hp_publish_call;RAISE;
 END;
 PROCEDURE request_withdrawal(p_publication VARCHAR2,p_actor VARCHAR2,p_rationale CLOB,p_id OUT VARCHAR2) IS n NUMBER;rev NUMBER;
 BEGIN
  SAVEPOINT hp_withdraw_call;reviewer(p_actor);
  IF p_rationale IS NULL OR DBMS_LOB.GETLENGTH(p_rationale)<20 OR DBMS_LOB.GETLENGTH(p_rationale)>1000 THEN
   RAISE_APPLICATION_ERROR(-20105,'Motivazione richiesta');END IF;
  SELECT revision INTO rev FROM hp_publication_clock WHERE id=1 FOR UPDATE;
  SELECT COUNT(*) INTO n FROM hp_active_publication WHERE id=p_publication;
  IF n<>1 THEN RAISE_APPLICATION_ERROR(-20106,'Pubblicazione non attiva');END IF;
  SELECT COUNT(*) INTO n FROM hp_withdrawal WHERE publication_id=p_publication AND state='pending';
  IF n<>0 THEN RAISE_APPLICATION_ERROR(-20106,'Richiesta gia presente');END IF;
  p_id:=LOWER(RAWTOHEX(SYS_GUID()));
  INSERT INTO hp_withdrawal(id,publication_id,author_id,rationale) VALUES(p_id,p_publication,p_actor,p_rationale);
  INSERT INTO hp_audit(id,actor_id,action,resource_key) VALUES(LOWER(RAWTOHEX(SYS_GUID())),p_actor,'publication.withdraw.request',p_id);
 EXCEPTION WHEN OTHERS THEN ROLLBACK TO hp_withdraw_call;RAISE;
 END;
 PROCEDURE decide_withdrawal(p_request VARCHAR2,p_version NUMBER,p_actor VARCHAR2,p_approve NUMBER,p_rationale CLOB) IS
  w hp_withdrawal%ROWTYPE;p hp_publication%ROWTYPE;rev NUMBER;n NUMBER;event_id VARCHAR2(32);
  target_row hp_effective_authorization%ROWTYPE;
 BEGIN
  SAVEPOINT hp_withdraw_decision;reviewer(p_actor);
  IF p_approve IS NULL OR p_approve NOT IN(0,1) OR p_rationale IS NULL OR DBMS_LOB.GETLENGTH(p_rationale)<20 OR DBMS_LOB.GETLENGTH(p_rationale)>1000 THEN
   RAISE_APPLICATION_ERROR(-20105,'Decisione motivata richiesta');END IF;
  SELECT revision INTO rev FROM hp_publication_clock WHERE id=1 FOR UPDATE;
  SELECT * INTO w FROM hp_withdrawal WHERE id=p_request FOR UPDATE;
  IF p_version IS NULL OR w.version<>p_version OR w.state<>'pending' THEN RAISE_APPLICATION_ERROR(-20102,'Versione richiesta diversa');END IF;
  IF w.author_id=p_actor THEN RAISE_APPLICATION_ERROR(-20101,'Secondo revisore richiesto');END IF;
  IF p_approve=1 THEN reviewer(w.author_id); END IF;
  SELECT * INTO p FROM hp_active_publication WHERE id=w.publication_id;
  IF p_approve=1 THEN
   IF p.operation='add' THEN
    SELECT COUNT(*) INTO n FROM hp_active_publication c WHERE c.operation='close' AND c.target_authorization_id=p.authorization_id;
    IF n>0 THEN RAISE_APPLICATION_ERROR(-20104,'Ritirare prima le chiusure dipendenti');END IF;
   END IF;
   event_id:=LOWER(RAWTOHEX(SYS_GUID()));rev:=rev+1;
   INSERT INTO hp_publication_event(id,publication_id,revision,kind,withdrawal_id,actor_id) VALUES(event_id,p.id,rev,'withdrawn',p_request,p_actor);
   IF p.operation='close' THEN
    SELECT * INTO target_row FROM hp_effective_authorization WHERE id=p.target_authorization_id;
    SELECT COUNT(*) INTO n FROM hp_effective_authorization x WHERE x.id<>target_row.id AND x.publication_revision>p.revision AND x.struttura_codice=target_row.struttura_codice
     AND x.principio_id=target_row.principio_id AND x.indicazione_codice=target_row.indicazione_codice
     AND (x.data_fine IS NULL OR x.data_fine>=target_row.data_inizio) AND (target_row.data_fine IS NULL OR x.data_inizio<=target_row.data_fine);
    IF n>0 THEN RAISE_APPLICATION_ERROR(-20104,'Il ritiro ripristinerebbe una sovrapposizione');END IF;
   END IF;
   notify(event_id,p.id,'withdrawn');
   UPDATE hp_publication_clock SET revision=rev WHERE id=1;
  END IF;
  UPDATE hp_withdrawal SET state=CASE WHEN p_approve=1 THEN 'approved' ELSE 'rejected' END,version=version+1,
   decided_by=p_actor,decision_rationale=p_rationale,decided_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE id=p_request;
  INSERT INTO hp_audit(id,actor_id,action,resource_key) VALUES(LOWER(RAWTOHEX(SYS_GUID())),p_actor,
   CASE WHEN p_approve=1 THEN 'publication.withdraw.approve' ELSE 'publication.withdraw.reject' END,p_request);
 EXCEPTION WHEN OTHERS THEN ROLLBACK TO hp_withdraw_decision;RAISE;
 END;
END;
/
