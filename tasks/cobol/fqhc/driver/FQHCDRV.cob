       IDENTIFICATION DIVISION.
       PROGRAM-ID.        FQHCDRV.
      * Minimal batch driver for CMS FQHC Pricer (FQHCCAL).
      * Reads one fixed-width claim per line from INPUT_FILE,
      * calls FQHCCAL, and writes one fixed-width output per line
      * to OUTPUT_FILE.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-FILE ASSIGN TO DYNAMIC WS-IN-PATH
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-IN-STATUS.
           SELECT OUT-FILE ASSIGN TO DYNAMIC WS-OUT-PATH
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-OUT-STATUS.

       DATA DIVISION.
       FILE SECTION.
       FD  IN-FILE.
       01  IN-LINE                      PIC X(31100).

       FD  OUT-FILE.
       01  OUT-LINE                     PIC X(15800).

       WORKING-STORAGE SECTION.
       01  WS-IN-PATH                   PIC X(256) VALUE SPACES.
       01  WS-OUT-PATH                  PIC X(256) VALUE SPACES.
       01  WS-IN-STATUS                 PIC XX VALUE SPACES.
       01  WS-OUT-STATUS                PIC XX VALUE SPACES.
       01  WS-EOF                       PIC X VALUE 'N'.
           88 EOF-REACHED               VALUE 'Y'.
       01  WS-OUT-LEN                   PIC 9(6) VALUE 0.

       01  INPUT-RECORD.
           05  I-CLAIM-LEVEL-INPUT.
               10  I-PROVIDER-NUMBER          PIC X(06).
               10  I-CARRIER-LOCALITY.
                   15  I-CARRIER              PIC X(05).
                   15  I-LOCALITY             PIC X(02).
               10  I-MA-PLAN-AMT              PIC 9(09)V99.
               10  I-SRVC-FROM-DATE           PIC 9(08).
               10  I-SRVC-THRU-DATE           PIC 9(08).
               10  I-SRVC-LINE-CNT            PIC 9(03).
           05  I-SERVICE-LINE OCCURS 450 TIMES
                     DEPENDING ON I-SRVC-LINE-CNT.
               10  I-LINE-LEVEL-INPUT.
                   15  I-HCPCS                PIC X(05).
                   15  I-MODIFIERS.
                       20  I-MODIFIER-1       PIC X(02).
                       20  I-MODIFIER-2       PIC X(02).
                       20  I-MODIFIER-3       PIC X(02).
                       20  I-MODIFIER-4       PIC X(02).
                       20  I-MODIFIER-5       PIC X(02).
                   15  I-LINE-SRVC-DATE       PIC 9(08).
                   15  I-REVENUE-CODE         PIC X(04).
                   15  I-TOT-UNITS            PIC 9(09).
                   15  I-COV-UNITS            PIC 9(09).
                   15  I-COV-CHARGES          PIC 9(09)V99.
               10  I-IOCE-LINE-FLAGS.
                   15  I-SRVC-IND             PIC X(02).
                   15  I-PYMT-IND             PIC X(02).
                   15  I-DISCOUNT-FACT        PIC 9(01).
                   15  I-LITEM-DENY-REJ-FLAG  PIC X(01).
                   15  I-PKG-FLAG             PIC X(01).
                   15  I-PYMT-ADJ-FLAG        PIC X(02).
                   15  I-PYMT-METHOD-FLAG     PIC X(01).
                   15  I-LITEM-ACT-FLAG       PIC X(01).
                   15  I-COMP-ADJ-FLAG        PIC X(02).

       01  OUTPUT-RECORD.
           05  O-CLAIM-LEVEL-OUTPUT.
               10  O-CALC-VERS                PIC X(07).
               10  O-TOT-CLM-PYMT             PIC 9(09)V99.
               10  O-TOT-CLM-COIN             PIC 9(09)V99.
               10  O-GEO-ADJ-FACT             PIC 9(01)V9(04).
               10  O-CLM-RETURN-CODE          PIC 9(02).
           05  O-LINE-LEVEL-OUTPUT OCCURS 450 TIMES
                   DEPENDING ON I-SRVC-LINE-CNT.
               10  O-LITEM-PYMT               PIC 9(09)V99.
               10  O-LITEM-ADD-ON-PYMT        PIC 9(09)V99.
               10  O-LITEM-COIN               PIC 9(09)V99.
               10  O-LITEM-RETURN-CODE        PIC 9(02).

       PROCEDURE DIVISION.
       MAIN-PARA.
           ACCEPT WS-IN-PATH FROM ARGUMENT-VALUE
           ACCEPT WS-OUT-PATH FROM ARGUMENT-VALUE
           IF WS-IN-PATH = SPACES OR WS-OUT-PATH = SPACES
               DISPLAY "USAGE: fqhc-oracle <input-file> <output-file>"
                   UPON STDERR
               MOVE 1 TO RETURN-CODE
               STOP RUN
           END-IF

           OPEN INPUT IN-FILE
           IF WS-IN-STATUS NOT = '00'
               DISPLAY "ERROR OPENING INPUT: " WS-IN-STATUS UPON STDERR
               MOVE 2 TO RETURN-CODE
               STOP RUN
           END-IF
           OPEN OUTPUT OUT-FILE
           IF WS-OUT-STATUS NOT = '00'
               DISPLAY "ERROR OPENING OUTPUT: " WS-OUT-STATUS
                   UPON STDERR
               MOVE 3 TO RETURN-CODE
               STOP RUN
           END-IF

           PERFORM UNTIL EOF-REACHED
               MOVE SPACES TO IN-LINE
               READ IN-FILE
                   AT END
                       SET EOF-REACHED TO TRUE
                   NOT AT END
                       IF IN-LINE NOT = SPACES
                           PERFORM PROCESS-CLAIM
                       END-IF
               END-READ
           END-PERFORM

           CLOSE IN-FILE
           CLOSE OUT-FILE
           STOP RUN.

       PROCESS-CLAIM.
           MOVE 450 TO I-SRVC-LINE-CNT
           INITIALIZE INPUT-RECORD
           INITIALIZE OUTPUT-RECORD
           MOVE IN-LINE(41:3) TO I-SRVC-LINE-CNT
           MOVE IN-LINE TO INPUT-RECORD
           CALL 'FQHCCAL' USING INPUT-RECORD OUTPUT-RECORD
           CANCEL 'FQHCCAL'
           COMPUTE WS-OUT-LEN = 36 + (35 * I-SRVC-LINE-CNT)
           MOVE SPACES TO OUT-LINE
           MOVE OUTPUT-RECORD(1:WS-OUT-LEN) TO OUT-LINE(1:WS-OUT-LEN)
           WRITE OUT-LINE.
