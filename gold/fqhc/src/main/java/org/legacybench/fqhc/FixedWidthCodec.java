package org.legacybench.fqhc;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;

import org.legacybench.fqhc.ClaimModels.ClaimInput;
import org.legacybench.fqhc.ClaimModels.ClaimOutput;
import org.legacybench.fqhc.ClaimModels.LineOutput;
import org.legacybench.fqhc.ClaimModels.ServiceLineInput;

/** Fixed-width parser and formatter matching CMS FQHC INPUT-RECORD and OUTPUT-RECORD. */
public final class FixedWidthCodec {
    private FixedWidthCodec() {}

    public static ClaimInput parseClaim(String line) {
        String provider = line.substring(0, 6);
        String carrier = line.substring(6, 11);
        String locality = line.substring(11, 13);
        BigDecimal maPlanAmt = parseImplied2(line.substring(13, 24));
        String fromDate = line.substring(24, 32);
        String thruDate = line.substring(32, 40);
        int lineCnt = Integer.parseInt(line.substring(40, 43).trim());

        List<ServiceLineInput> lines = new ArrayList<>(lineCnt);
        for (int i = 0; i < lineCnt; i++) {
            int off = 43 + i * 69;
            String s = line.substring(off, off + 69);
            lines.add(new ServiceLineInput(
                    s.substring(0, 5),
                    s.substring(5, 15),
                    s.substring(15, 23),
                    s.substring(23, 27),
                    Long.parseLong(s.substring(27, 36).trim()),
                    Long.parseLong(s.substring(36, 45).trim()),
                    parseImplied2(s.substring(45, 56)),
                    s.substring(56, 58),
                    s.substring(58, 60),
                    Integer.parseInt(s.substring(60, 61)),
                    s.substring(61, 62),
                    s.substring(62, 63),
                    s.substring(63, 65),
                    s.substring(65, 66),
                    s.substring(66, 67),
                    s.substring(67, 69)
            ));
        }
        return new ClaimInput(provider, carrier, locality, maPlanAmt, fromDate, thruDate, lines);
    }

    public static String formatOutput(ClaimOutput out) {
        StringBuilder sb = new StringBuilder(36 + 35 * out.lines().size());
        sb.append(String.format("%-7.7s", out.calcVers()));
        sb.append(formatImplied2(out.totClmPymt(), 11));
        sb.append(formatImplied2(out.totClmCoin(), 11));
        sb.append(formatImplied4(out.geoAdjFact(), 5));
        sb.append(String.format("%02d", out.clmReturnCode()));
        for (LineOutput ln : out.lines()) {
            sb.append(formatImplied2(ln.pymt(), 11));
            sb.append(formatImplied2(ln.addOnPymt(), 11));
            sb.append(formatImplied2(ln.coin(), 11));
            sb.append(String.format("%02d", ln.returnCode()));
        }
        return sb.toString();
    }

    private static BigDecimal parseImplied2(String raw) {
        return new BigDecimal(raw.trim()).movePointLeft(2);
    }

    private static String formatImplied2(BigDecimal val, int width) {
        long cents = val.setScale(2, RoundingMode.HALF_UP).movePointRight(2).longValueExact();
        return String.format("%0" + width + "d", Math.abs(cents));
    }

    private static String formatImplied4(BigDecimal val, int width) {
        long scaled = val.setScale(4, RoundingMode.HALF_UP).movePointRight(4).longValueExact();
        return String.format("%0" + width + "d", Math.abs(scaled));
    }
}
