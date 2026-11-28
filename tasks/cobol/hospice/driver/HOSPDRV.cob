       IDENTIFICATION DIVISION.
       PROGRAM-ID.        HOSPDRV.
      * Minimal batch driver for CMS Hospice Pricer (HOSPR210).
      * Reads one 315-byte BILL-315-DATA claim per line, calls HOSPR210,
      * and writes the 315-byte priced BILL-315-DATA record per line.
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
       01  IN-LINE                      PIC X(315).

       FD  OUT-FILE.
       01  OUT-LINE                     PIC X(315).

       WORKING-STORAGE SECTION.
       01  WS-IN-PATH                   PIC X(256) VALUE SPACES.
       01  WS-OUT-PATH                  PIC X(256) VALUE SPACES.
       01  WS-IN-STATUS                 PIC XX VALUE SPACES.
       01  WS-OUT-STATUS                PIC XX VALUE SPACES.
       01  WS-EOF                       PIC X VALUE 'N'.
           88 EOF-REACHED               VALUE 'Y'.
       01  BILL-315-DATA                PIC X(315) VALUE SPACES.

       PROCEDURE DIVISION.
       MAIN-PARA.
           ACCEPT WS-IN-PATH FROM ARGUMENT-VALUE
           ACCEPT WS-OUT-PATH FROM ARGUMENT-VALUE
           IF WS-IN-PATH = SPACES OR WS-OUT-PATH = SPACES
               DISPLAY "USAGE: hospice-oracle <in> <out>"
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
                           MOVE IN-LINE TO BILL-315-DATA
                           CALL 'HOSPR210' USING BILL-315-DATA
                           CANCEL 'HOSPR210'
                           MOVE BILL-315-DATA TO OUT-LINE
                           WRITE OUT-LINE
                       END-IF
               END-READ
           END-PERFORM

           CLOSE IN-FILE
           CLOSE OUT-FILE
           STOP RUN.
