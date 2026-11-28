       IDENTIFICATION DIVISION.
       PROGRAM-ID.        OPPSDRV.
      * Minimal batch driver for CMS OPPS Pricer (OPPSCAL, 41,918 LOC).
      * Reads one fixed-width claim per line, calls OPPSCAL + CANCEL,
      * and writes one fixed-width output record per line.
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
       01  IN-LINE                      PIC X(28000).

       FD  OUT-FILE.
       01  OUT-LINE                     PIC X(21000).

       WORKING-STORAGE SECTION.
       01  WS-IN-PATH                   PIC X(256) VALUE SPACES.
       01  WS-OUT-PATH                  PIC X(256) VALUE SPACES.
       01  WS-IN-STATUS                 PIC XX VALUE SPACES.
       01  WS-OUT-STATUS                PIC XX VALUE SPACES.
       01  WS-EOF                       PIC X VALUE 'N'.
           88 EOF-REACHED               VALUE 'Y'.
       01  WS-CNT                       PIC 9(03) VALUE 0.
       01  WS-I                         PIC 9(03) VALUE 0.
       01  WS-POS                       PIC 9(06) VALUE 0.
       01  WS-OUT-POS                   PIC 9(06) VALUE 0.
       01  WS-WINX-REC.
           05  WS-WINX-UNSIGNED         PIC 9V9(04) VALUE 0.
       01  WS-WINX-X REDEFINES WS-WINX-REC PIC X(05).

       01  L-PROV-SPEC-AREA.
           05  L-PSF-HDR                PIC X(162).
           05  L-PSF-APC-TABLE          OCCURS 999 TIMES.
               10  L-PSF-APC            PIC X(04).
               10  L-PSF-RED-COIN       PIC 9(04)V99.

       01  OPPS-LINE-CNT                PIC 9(08) COMP VALUE 0.
       01  OCE-DATA.
           05  OPPS-OCE-LINE            OCCURS 450 TIMES
                                        PIC X(49).
       01  L-SERVICE-FROM-DATE          PIC 9(08) VALUE 0.
       01  BENE-DEDUCT-REC.
           05  BENE-DEDUCT              PIC 9(03)V9(02) VALUE 0.
       01  BENE-BLOOD-PINTS             PIC 9(01) VALUE 0.

       01  A-ADDITIONAL-VARIABLES.
           05  A-CALC-VERS              PIC X(07).
           05  A-TOTAL-CLM-DEDUCT       PIC 9(03)V9(02).
           05  A-OUTLIER-PYMT           PIC 9(07)V9(02).
           05  A-TOT-CLM-PYMT           PIC 9(07)V9(02).
           05  A-TOT-CLM-CHRG           PIC 9(07)V9(02).
           05  A-CLM-RTN-CODE           PIC 9(02).
           05  A-MSA                    PIC X(04).
           05  A-CBSA                   PIC X(05).
           05  A-WINX                   PIC S9V9(04).
           05  A-BLOOD-PINTS-USED       PIC 9(01).
           05  A-BLOOD-DEDUCT-DUE       PIC 9(05)V9(02).
           05  A-DEVICE-CREDIT-QD       PIC 9(07)V9(02).
           05  A-LINE-ITEMS             OCCURS 450 TIMES.
               10  A-LITEM-PYMT         PIC 9(07)V9(02).
               10  A-LITEM-REIM         PIC 9(07)V9(02).
               10  A-TOTAL-LN-DEDUCT    PIC 9(03)V9(02).
               10  A-ADJ-COIN           PIC 9(05)V9(02).
               10  A-RED-COIN           PIC 9(05)V9(02).
               10  A-BLOOD-LN-DEDUCT    PIC 9(05)V9(02).
               10  A-RETURN-CODE        PIC 9(02).

       01  OCE-IN-DATE.
           05  OCE-IN-LINES             OCCURS 450 TIMES.
               10  FILLER               PIC X(15).
               10  OPPS-LITEM-DOS       PIC 9(08).
               10  OPPS-LITEM-RVCD      PIC X(04).
               10  FILLER               PIC X(19).

       01  L-TYPE-OF-BILL               PIC X(03) VALUE SPACES.
       01  L-DEVICE-CREDIT-REC.
           05  L-DEVICE-CREDIT          PIC 9(07)V9(02) VALUE 0.
       01  L-PAYER-ONLY-VALUE-CODES     PIC X(90) VALUE ALL '0'.
       01  L-PRIOR-OUTL-REC.
           05  L-PRIOR-OUTL-TOTAL       PIC 9(10)V9(02) VALUE 0.
       01  L-PRIOR-PYMT-REC.
           05  L-PRIOR-PYMT-TOTAL       PIC 9(10)V9(02) VALUE 0.

       PROCEDURE DIVISION.
       MAIN-PARA.
           ACCEPT WS-IN-PATH FROM ARGUMENT-VALUE
           ACCEPT WS-OUT-PATH FROM ARGUMENT-VALUE
           IF WS-IN-PATH = SPACES OR WS-OUT-PATH = SPACES
               DISPLAY "USAGE: opps-oracle <in> <out>" UPON STDERR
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
           INITIALIZE L-PROV-SPEC-AREA
           INITIALIZE OCE-DATA
           INITIALIZE A-ADDITIONAL-VARIABLES
           INITIALIZE OCE-IN-DATE
           MOVE IN-LINE(1:162)   TO L-PSF-HDR
           MOVE IN-LINE(163:8)   TO L-SERVICE-FROM-DATE
           MOVE IN-LINE(171:5)   TO BENE-DEDUCT-REC
           MOVE IN-LINE(176:1)   TO BENE-BLOOD-PINTS
           MOVE IN-LINE(177:3)   TO L-TYPE-OF-BILL
           MOVE IN-LINE(180:9)   TO L-DEVICE-CREDIT-REC
           MOVE IN-LINE(189:90)  TO L-PAYER-ONLY-VALUE-CODES
           MOVE IN-LINE(279:12)  TO L-PRIOR-OUTL-REC
           MOVE IN-LINE(291:12)  TO L-PRIOR-PYMT-REC
           MOVE IN-LINE(303:3)   TO WS-CNT
           MOVE WS-CNT           TO OPPS-LINE-CNT

           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-CNT
               COMPUTE WS-POS = 306 + ((WS-I - 1) * 61)
               MOVE IN-LINE(WS-POS:49) TO OPPS-OCE-LINE(WS-I)
               COMPUTE WS-POS = WS-POS + 49
               MOVE IN-LINE(WS-POS:8)  TO OPPS-LITEM-DOS(WS-I)
               COMPUTE WS-POS = WS-POS + 8
               MOVE IN-LINE(WS-POS:4)  TO OPPS-LITEM-RVCD(WS-I)
           END-PERFORM

           CALL 'OPPSCAL' USING OPPS-LINE-CNT
                                OCE-DATA
                                A-ADDITIONAL-VARIABLES
                                L-PROV-SPEC-AREA
                                L-SERVICE-FROM-DATE
                                BENE-DEDUCT
                                BENE-BLOOD-PINTS
                                OCE-IN-DATE
                                L-TYPE-OF-BILL
                                L-DEVICE-CREDIT
                                L-PAYER-ONLY-VALUE-CODES
                                L-PRIOR-OUTL-TOTAL
                                L-PRIOR-PYMT-TOTAL
           CANCEL 'OPPSCAL'

           MOVE SPACES TO OUT-LINE
           MOVE A-WINX TO WS-WINX-UNSIGNED
           MOVE A-ADDITIONAL-VARIABLES(1:72) TO OUT-LINE(1:72)
           MOVE WS-WINX-X TO OUT-LINE(51:5)
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-CNT
               COMPUTE WS-OUT-POS = 73 + ((WS-I - 1) * 46)
               MOVE A-LINE-ITEMS(WS-I) TO OUT-LINE(WS-OUT-POS:46)
           END-PERFORM
           WRITE OUT-LINE.
