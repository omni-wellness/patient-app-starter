---------------------------- MODULE AppCreator ------------------------------
EXTENDS Naturals
AppCreatorStates == {"candidate", "modeled", "rehearsed", "save", "specified"}
AppCreatorTransitions ==
    { <<"candidate", "specified">>,
      <<"modeled", "rehearsed">>,
      <<"rehearsed", "save">>,
      <<"specified", "modeled">> }
CONSTANT RequireModel, RequireReplay, RequireTemplate, KeepPatient, Stories, Steps, Success, Exceptions
Covers(edges, i) == \E n \in 1..Steps : (16*i+n) \in edges
StoryCoverage == /\ Success \cap Exceptions = {}
                 /\ \A i \in 1..Stories : Covers(Success,i) /\ Covers(Exceptions,i)
                 /\ \A w \in Success \cup Exceptions :
                      (w \div 16) \in 1..Stories /\ (w % 16) \in 1..Steps
VARIABLES stage, revision, modeled, rehearsed, owned, complete, patient, template
vars == <<stage,revision,modeled,rehearsed,owned,complete,patient,template>>
Revisions == {1,2}
Init == /\ stage = "candidate" /\ revision = 1
        /\ patient \in BOOLEAN /\ template = 0
        /\ modeled = 0 /\ rehearsed = 0 /\ owned = TRUE /\ complete = FALSE
Move(to) == /\ stage' = to /\ <<stage, to>> \in AppCreatorTransitions
Specify == /\ Move("specified")
           /\ UNCHANGED <<revision,modeled,rehearsed,owned,complete,patient,template>>
Model == /\ Move("modeled") /\ modeled' \in Revisions
         /\ (~RequireModel \/ modeled' = revision)
         /\ UNCHANGED <<revision,rehearsed,owned,complete,patient,template>>
Rehearse == /\ Move("rehearsed") /\ rehearsed' \in Revisions /\ complete' \in BOOLEAN
            /\ (~RequireReplay \/ (complete' /\ rehearsed' = revision))
            /\ template' \in 0..2
            /\ (~RequireTemplate \/ ~patient \/ template' = revision)
            /\ UNCHANGED <<revision,modeled,owned,patient>>
Save == /\ Move("save") /\ owned
        /\ UNCHANGED <<revision,modeled,rehearsed,owned,complete,patient,template>>
Stop == /\ stage # "save" /\ owned /\ owned' = FALSE
        /\ UNCHANGED <<stage,revision,modeled,rehearsed,complete,patient,template>>
Edit == /\ revision = 1 /\ stage # "save" /\ revision' = 2
        /\ stage' = "candidate" /\ modeled' = 0 /\ rehearsed' = 0 /\ complete' = FALSE
        /\ template' = 0 /\ patient' \in BOOLEAN /\ (~KeepPatient \/ (patient => patient'))
        /\ UNCHANGED owned
Next == Specify \/ Model \/ Rehearse \/ Save \/ Stop \/ Edit
Spec == Init /\ [][Next]_vars
TypeOK == /\ stage \in AppCreatorStates /\ revision \in Revisions
          /\ patient \in BOOLEAN /\ template \in 0..2
          /\ modeled \in 0..2 /\ rehearsed \in 0..2 /\ owned \in BOOLEAN /\ complete \in BOOLEAN
DeclaredMoves == [][stage' = stage \/ (revision' # revision /\ stage' = "candidate") \/
                     <<stage,stage'>> \in AppCreatorTransitions]_vars
PreservesPatient == [][patient => patient']_vars
ExactModel == stage = "save" => modeled = revision
ExactRehearsal == stage = "save" => (rehearsed = revision /\ complete)
ExactTemplate == (stage = "save" /\ patient) => template = revision
NoPatientSave == ~(stage = "save" /\ patient /\ revision = 2)
CurrentOwner == stage = "save" => owned
=============================================================================
