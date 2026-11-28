package org.legacybench.fqhc;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import org.legacybench.fqhc.ClaimModels.ClaimInput;
import org.legacybench.fqhc.ClaimModels.ClaimOutput;

/** CLI entrypoint: java -jar target/fqhc-pricer.jar <input-file> <output-file> [--rates-dir <dir>] */
public final class FqhcPricerApp {

    public static void main(String[] args) throws IOException {
        if (args.length < 2) {
            System.err.println("Usage: java -jar fqhc-pricer.jar <input-file> <output-file> [--rates-dir <dir>]");
            System.exit(1);
        }
        Path inputFile = Path.of(args[0]);
        Path outputFile = Path.of(args[1]);
        Path ratesDir = Path.of("cobol");
        for (int i = 2; i < args.length - 1; i++) {
            if ("--rates-dir".equals(args[i])) {
                ratesDir = Path.of(args[i + 1]);
            }
        }
        if (!Files.isDirectory(ratesDir)) {
            ratesDir = Path.of("/opt/cobol/fqhc/cobol");
        }

        RateRepository rates = RateRepository.loadFromDir(ratesDir);
        FqhcPricingEngine engine = new FqhcPricingEngine(rates);

        List<String> outLines = new ArrayList<>();
        for (String raw : Files.readAllLines(inputFile, StandardCharsets.ISO_8859_1)) {
            if (raw.trim().isEmpty()) {
                continue;
            }
            ClaimInput claim = FixedWidthCodec.parseClaim(raw);
            ClaimOutput priced = engine.price(claim);
            outLines.add(FixedWidthCodec.formatOutput(priced));
        }
        Files.write(outputFile, outLines, StandardCharsets.ISO_8859_1);
    }
}
