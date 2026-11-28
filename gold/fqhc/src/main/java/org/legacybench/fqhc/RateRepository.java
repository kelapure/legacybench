package org.legacybench.fqhc;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Loads CMS FQHC base, add-on, GFTF, and GAF rate tables from BASE*.txt files. */
public final class RateRepository {

    public record DatedRate(String effDate, BigDecimal rate) {}

    private final List<DatedRate> baseRates;
    private final List<DatedRate> addOnRates;
    private final List<DatedRate> gftfRates;
    private final Map<String, List<DatedRate>> gafByCarrierLoc;

    private RateRepository(
            List<DatedRate> baseRates,
            List<DatedRate> addOnRates,
            List<DatedRate> gftfRates,
            Map<String, List<DatedRate>> gafByCarrierLoc
    ) {
        this.baseRates = baseRates;
        this.addOnRates = addOnRates;
        this.gftfRates = gftfRates;
        this.gafByCarrierLoc = gafByCarrierLoc;
    }

    public static RateRepository loadFromDir(Path dir) throws IOException {
        List<DatedRate> base = loadSimpleTable(dir.resolve("BASEBASE.txt"), 2);
        List<DatedRate> addon = loadSimpleTable(dir.resolve("BASEADD.txt"), 4);
        List<DatedRate> gftf = loadSimpleTable(dir.resolve("BASEGFTF.txt"), 2);
        Map<String, List<DatedRate>> gaf = loadGafTable(dir.resolve("BASEGAF.txt"));
        return new RateRepository(base, addon, gftf, gaf);
    }

    private static List<DatedRate> loadSimpleTable(Path file, int scale) throws IOException {
        List<DatedRate> out = new ArrayList<>();
        for (String raw : Files.readAllLines(file, StandardCharsets.ISO_8859_1)) {
            String line = raw.replace("\u001A", "").trim();
            if (line.isEmpty() || line.startsWith("*")) {
                continue;
            }
            String[] parts = line.split("\\s+");
            if (parts.length >= 2) {
                BigDecimal val = new BigDecimal(parts[1]).movePointLeft(scale);
                out.add(new DatedRate(parts[0], val));
            }
        }
        out.sort(Comparator.comparing(DatedRate::effDate));
        return out;
    }

    private static Map<String, List<DatedRate>> loadGafTable(Path file) throws IOException {
        Map<String, List<DatedRate>> map = new HashMap<>();
        for (String raw : Files.readAllLines(file, StandardCharsets.ISO_8859_1)) {
            String line = raw.replace("\u001A", "").trim();
            if (line.isEmpty() || line.startsWith("*")) {
                continue;
            }
            String[] parts = line.split("\\s+");
            if (parts.length >= 3) {
                BigDecimal val = new BigDecimal(parts[2]).movePointLeft(3);
                map.computeIfAbsent(parts[0], k -> new ArrayList<>())
                        .add(new DatedRate(parts[1], val));
            }
        }
        for (List<DatedRate> list : map.values()) {
            list.sort(Comparator.comparing(DatedRate::effDate));
        }
        return map;
    }

    public BigDecimal lookupBaseRate(String serviceDate) {
        return lookupLatest(baseRates, serviceDate);
    }

    public BigDecimal lookupAddOnRate(String serviceDate) {
        return lookupLatest(addOnRates, serviceDate);
    }

    public BigDecimal lookupGftfRate(String serviceDate) {
        return lookupLatest(gftfRates, serviceDate);
    }

    public BigDecimal lookupGaf(String carrierLocality, String serviceDate) {
        List<DatedRate> entries = gafByCarrierLoc.get(carrierLocality);
        if (entries == null) {
            return BigDecimal.ZERO;
        }
        return lookupLatest(entries, serviceDate);
    }

    private static BigDecimal lookupLatest(List<DatedRate> entries, String serviceDate) {
        BigDecimal best = BigDecimal.ZERO;
        for (DatedRate entry : entries) {
            if (entry.effDate().compareTo(serviceDate) <= 0) {
                best = entry.rate();
            } else {
                break;
            }
        }
        return best;
    }
}
