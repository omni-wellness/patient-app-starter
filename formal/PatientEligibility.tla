--------------------- MODULE PatientEligibility ---------------------
EXTENDS Naturals

CONSTANT Recheck
VARIABLES role, evidence, scope, browser, phase, violation
vars == <<role, evidence, scope, browser, phase, violation>>

Valid == scope = "bound" /\
    ((role = "adult" /\ evidence = "identity") \/
     (role = "guardian" /\ evidence = "consentAndAuthority"))
Init ==
    /\ role \in {"adult", "guardian", "minor"}
    /\ evidence \in {"unverified", "identity", "authority", "consentAndAuthority"}
    /\ scope \in {"bound", "otherDependent", "otherPublication"}
    /\ browser = FALSE /\ phase = "closed" /\ violation = FALSE

Login ==
    /\ Valid /\ ~browser /\ browser' = TRUE
    /\ UNCHANGED <<role, evidence, scope, phase, violation>>

Invalidate ==
    /\ scope = "bound" /\ scope' \in {"expired", "revoked", "otherDependent", "otherPublication"}
    /\ UNCHANGED <<role, evidence, browser, phase, violation>>

Act(next, direct) ==
    /\ IF direct \/ Recheck THEN Valid ELSE browser
    /\ direct \/ browser
    /\ <<phase, next>> \in {<<"closed","read">>, <<"closed","submitted">>,
          <<"closed","checkout">>, <<"read","submitted">>, <<"read","checkout">>,
          <<"submitted","approved">>, <<"approved","released">>}
    /\ phase' = next /\ violation' = (violation \/ ~Valid)
    /\ UNCHANGED <<role, evidence, scope, browser>>

Next ==
    \/ Login \/ Invalidate
    \/ \E next \in {"read","submitted","checkout","approved","released"}, direct \in BOOLEAN :
          Act(next, direct)
    \/ UNCHANGED vars

Spec == Init /\ [][Next]_vars
Authorized == ~violation
NoGuardianRelease == ~(phase = "released" /\ role = "guardian" /\ browser)
NoAdultCheckout == ~(phase = "checkout" /\ role = "adult")
=====================================================================
