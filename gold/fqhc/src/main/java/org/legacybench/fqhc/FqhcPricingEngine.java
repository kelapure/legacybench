package org.legacybench.fqhc;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeMap;

import org.legacybench.fqhc.ClaimModels.ClaimInput;
import org.legacybench.fqhc.ClaimModels.ClaimOutput;
import org.legacybench.fqhc.ClaimModels.LineOutput;
import org.legacybench.fqhc.ClaimModels.ServiceLineInput;

/** Exact Java 17 port of CMS FQHCCAL.cob business rules and BigDecimal rounding. */
public final class FqhcPricingEngine {

    private static final String CALC_VERSION = "C2019.0";
    private static final String FQHC_PPS_START_DATE = "20141001";
    private static final String GFTF_PPS_START_DATE = "20160101";
    private static final BigDecimal COIN_RATE = new BigDecimal("0.20");
    private static final BigDecimal ZERO = BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP);

    private final RateRepository rates;

    public FqhcPricingEngine(RateRepository rates) {
        this.rates = rates;
    }

    private static final class DaySummary {
        final String date;
        BigDecimal basePmtRate = ZERO;
        BigDecimal addOnPmtRate = BigDecimal.ZERO;
        BigDecimal gaf = BigDecimal.ZERO;
        BigDecimal totMedicalCharges = ZERO;
        BigDecimal totMentalCharges = ZERO;
        BigDecimal totMod59Charges = ZERO;
        BigDecimal totPreventiveCharges = ZERO;
        boolean medicalPaidPresent;
        boolean mentalPaidPresent;
        boolean mod59PaidPresent;
        boolean otherPkgPresent;
        boolean preventivePresent;

        DaySummary(String date) {
            this.date = date;
        }
    }

    public ClaimOutput price(ClaimInput claim) {
        int n = claim.lines().size();
        LineOutput[] outputs = new LineOutput[n];
        for (int i = 0; i < n; i++) {
            outputs[i] = LineOutput.zero(0);
        }

        if (!isAllDigits(claim.srvcFromDate()) || claim.srvcFromDate().compareTo(FQHC_PPS_START_DATE) < 0) {
            return new ClaimOutput(CALC_VERSION, ZERO, ZERO, BigDecimal.ZERO, 2, List.of(outputs));
        }

        boolean maClaim = false;
        boolean gftfClaim = false;
        TreeMap<String, DaySummary> dayMap = new TreeMap<>();

        // Step 1: Validate every line, look up rates, populate day summary table
        for (int i = 0; i < n; i++) {
            ServiceLineInput ln = claim.lines().get(i);

            if (ln.isPaidGftf()) {
                gftfClaim = true;
                if (claim.srvcFromDate().compareTo(GFTF_PPS_START_DATE) < 0) {
                    return new ClaimOutput(CALC_VERSION, ZERO, ZERO, BigDecimal.ZERO, 2, List.of(outputs));
                }
            }

            if (ln.isMaClaimRev()) {
                if (claim.maPlanAmt().compareTo(BigDecimal.ZERO) > 0) {
                    maClaim = true;
                } else {
                    outputs[i] = LineOutput.zero(17);
                    continue;
                }
            }

            int ioceErr = checkIoceFlags(ln);
            if (ioceErr >= 10) {
                outputs[i] = LineOutput.zero(ioceErr);
                continue;
            }
            if (ln.isNotPaid() || ln.isTelehealth()) {
                continue;
            }

            BigDecimal baseRate = gftfClaim
                    ? rates.lookupGftfRate(ln.lineSrvcDate())
                    : rates.lookupBaseRate(ln.lineSrvcDate());
            if (baseRate.compareTo(BigDecimal.ZERO) == 0) {
                outputs[i] = LineOutput.zero(18);
                continue;
            }

            BigDecimal addOnRate = gftfClaim
                    ? BigDecimal.ONE
                    : rates.lookupAddOnRate(ln.lineSrvcDate());
            if (addOnRate.compareTo(BigDecimal.ZERO) == 0) {
                outputs[i] = LineOutput.zero(20);
                continue;
            }

            BigDecimal gaf = gftfClaim
                    ? BigDecimal.ONE
                    : rates.lookupGaf(claim.carrierLocality(), ln.lineSrvcDate());
            if (gaf.compareTo(BigDecimal.ZERO) == 0) {
                outputs[i] = LineOutput.zero(19);
                continue;
            }

            DaySummary ds = dayMap.computeIfAbsent(ln.lineSrvcDate(), d -> {
                DaySummary created = new DaySummary(d);
                created.basePmtRate = baseRate;
                created.addOnPmtRate = addOnRate;
                created.gaf = gaf;
                return created;
            });

            if (ln.isMedicalLine()) {
                ds.totMedicalCharges = ds.totMedicalCharges.add(ln.covCharges());
                if (ln.isPaidLine()) ds.medicalPaidPresent = true;
            }
            if (ln.isMentalLine()) {
                ds.totMentalCharges = ds.totMentalCharges.add(ln.covCharges());
                if (ln.isPaidLine()) ds.mentalPaidPresent = true;
            }
            if (ln.isMod59Line()) {
                ds.totMod59Charges = ds.totMod59Charges.add(ln.covCharges());
                if (ln.isPaidLine()) ds.mod59PaidPresent = true;
            }
            if (ln.isNoAddtnlPymt() && ln.isPkgEncounter()) {
                ds.otherPkgPresent = true;
            }
            if (ln.isNoAddtnlPymt() && ln.isPkgPreventive()) {
                ds.preventivePresent = true;
                ds.totPreventiveCharges = ds.totPreventiveCharges.add(ln.covCharges());
            }
        }

        BigDecimal claimGaf = dayMap.isEmpty() ? BigDecimal.ZERO : dayMap.lastEntry().getValue().gaf;
        BigDecimal totClmPymt = ZERO;
        BigDecimal totClmCoin = ZERO;

        // Step 2: Calculate payment and coinsurance for each line
        if (!dayMap.isEmpty()) {
            for (int i = 0; i < n; i++) {
                if (outputs[i].returnCode() >= 10) {
                    continue;
                }
                ServiceLineInput ln = claim.lines().get(i);
                int lineRc = 0;
                BigDecimal linePymt = ZERO;
                BigDecimal lineAddOn = ZERO;
                BigDecimal lineCoin = ZERO;

                if (ln.isNotPaid() || ln.isTelehealth()) {
                    lineRc = 8;
                }
                if (ln.isNoAddtnlPymt() && (ln.isPkgEncounter() || ln.isPkgPreventive())) {
                    lineRc = 9;
                }

                if (ln.isPaidLine()) {
                    DaySummary ds = dayMap.get(ln.lineSrvcDate());
                    if (ds != null) {
                        BigDecimal ppsRate;
                        if (ln.isPaidWithAddOn()) {
                            BigDecimal preAddOn = ds.basePmtRate.multiply(ds.gaf).setScale(2, RoundingMode.HALF_UP);
                            ppsRate = preAddOn.multiply(ds.addOnPmtRate).setScale(2, RoundingMode.HALF_UP);
                            lineAddOn = ppsRate.subtract(preAddOn).abs().setScale(2, RoundingMode.HALF_UP);
                        } else {
                            ppsRate = ds.basePmtRate.multiply(ds.gaf).setScale(2, RoundingMode.HALF_UP);
                        }

                        if (maClaim && ln.isMaClaimRev()) {
                            if (ppsRate.compareTo(claim.maPlanAmt()) > 0) {
                                linePymt = ppsRate.subtract(claim.maPlanAmt()).setScale(2, RoundingMode.HALF_UP);
                                lineRc = 6;
                            } else {
                                linePymt = ZERO;
                                lineRc = 7;
                            }
                            lineCoin = ZERO;
                        } else {
                            if (ln.isMedicalLine()) {
                                linePymt = ds.totMedicalCharges.compareTo(ppsRate) < 0 ? ds.totMedicalCharges : ppsRate;
                            }
                            if (ln.isMentalLine()) {
                                linePymt = ds.totMentalCharges.compareTo(ppsRate) < 0 ? ds.totMentalCharges : ppsRate;
                            }
                            if (ln.isMod59Line()) {
                                linePymt = ds.totMod59Charges.compareTo(ppsRate) < 0 ? ds.totMod59Charges : ppsRate;
                            }

                            boolean paidAtPps = linePymt.compareTo(ppsRate) == 0;
                            if (ln.isPaidEncounter()) {
                                if (paidAtPps) {
                                    lineRc = 1;
                                } else {
                                    lineRc = 2;
                                    lineAddOn = ZERO;
                                }
                            } else if (ln.isPaidWithAddOn()) {
                                if (paidAtPps) {
                                    lineRc = 5;
                                } else {
                                    lineRc = 2;
                                    lineAddOn = ZERO;
                                }
                            } else if (ln.isPaidGftf()) {
                                if (paidAtPps) {
                                    lineRc = 21;
                                } else {
                                    lineRc = 22;
                                    lineAddOn = ZERO;
                                }
                            }

                            // Coinsurance calculation
                            if (!ds.preventivePresent) {
                                lineCoin = linePymt.multiply(COIN_RATE).setScale(2, RoundingMode.HALF_UP);
                            } else if (!ds.otherPkgPresent) {
                                lineCoin = ZERO;
                                if (lineRc == 1 || lineRc == 5) lineRc = 3;
                                else if (lineRc == 2) lineRc = 4;
                            } else {
                                boolean skipPrevAdj = (ln.isMentalLine() && ds.medicalPaidPresent)
                                        || (ln.isMod59Line() && (ds.medicalPaidPresent || ds.mentalPaidPresent));
                                if (skipPrevAdj) {
                                    lineCoin = linePymt.multiply(COIN_RATE).setScale(2, RoundingMode.HALF_UP);
                                } else {
                                    if (linePymt.compareTo(ds.totPreventiveCharges) > 0) {
                                        BigDecimal baseCoin = linePymt.subtract(ds.totPreventiveCharges)
                                                .setScale(2, RoundingMode.HALF_UP);
                                        lineCoin = baseCoin.multiply(COIN_RATE).setScale(2, RoundingMode.HALF_UP);
                                    } else {
                                        lineCoin = ZERO;
                                    }
                                    if (lineRc == 1 || lineRc == 5) lineRc = 3;
                                    else if (lineRc == 2) lineRc = 4;
                                }
                            }
                        }

                        totClmPymt = totClmPymt.add(linePymt);
                        totClmCoin = totClmCoin.add(lineCoin);
                    }
                }

                outputs[i] = new LineOutput(linePymt, lineAddOn, lineCoin, lineRc);
            }
        }

        return new ClaimOutput(CALC_VERSION, totClmPymt, totClmCoin, claimGaf, 1, List.of(outputs));
    }

    private static int checkIoceFlags(ServiceLineInput ln) {
        if (ln.isNonCovered()) return 15;
        if (!ln.isNotDenyReject()) return 14;
        if (!(ln.isTelehealth() || ln.isPaidEncounter() || ln.isNotPaid()
                || ln.isNoAddtnlPymt() || ln.isPaidWithAddOn() || ln.isPaidGftf())) {
            return 11;
        }
        if (!(ln.isNotPkg() || ln.isPkgEncounter() || ln.isPkgPreventive())) return 13;
        if (!ln.isFqhcPpsService()) return 10;
        if (!(ln.isOtherLine() || ln.isMedicalLine() || ln.isMentalLine() || ln.isMod59Line())) {
            return 12;
        }
        return 0;
    }

    private static boolean isAllDigits(String s) {
        if (s == null || s.isEmpty()) return false;
        for (int i = 0; i < s.length(); i++) {
            if (!Character.isDigit(s.charAt(i))) return false;
        }
        return true;
    }
}
