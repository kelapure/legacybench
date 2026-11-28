package org.legacybench.fqhc;

import java.math.BigDecimal;
import java.util.List;

/** Clean domain models mirroring CMS FQHC INPUT-RECORD and OUTPUT-RECORD. */
public final class ClaimModels {
    private ClaimModels() {}

    public record ServiceLineInput(
            String hcpcs,
            String modifiers,
            String lineSrvcDate,
            String revenueCode,
            long totUnits,
            long covUnits,
            BigDecimal covCharges,
            String srvcInd,
            String pymtInd,
            int discountFact,
            String denyRejFlag,
            String pkgFlag,
            String pymtAdjFlag,
            String pymtMethodFlag,
            String litemActFlag,
            String compAdjFlag
    ) {
        public boolean isPaidEncounter() { return "10".equals(pymtInd); }
        public boolean isNotPaid() { return "11".equals(pymtInd); }
        public boolean isNoAddtnlPymt() { return "12".equals(pymtInd); }
        public boolean isPaidWithAddOn() { return "13".equals(pymtInd); }
        public boolean isPaidGftf() { return "14".equals(pymtInd); }
        public boolean isTelehealth() { return " 2".equals(pymtInd); }
        public boolean isPaidLine() { return isPaidEncounter() || isPaidWithAddOn() || isPaidGftf(); }

        public boolean isMaClaimRev() { return "0519".equals(revenueCode); }
        public boolean isNotDenyReject() { return "0".equals(denyRejFlag); }
        public boolean isNotPkg() { return "0".equals(pkgFlag); }
        public boolean isPkgEncounter() { return "5".equals(pkgFlag); }
        public boolean isPkgPreventive() { return "6".equals(pkgFlag); }
        public boolean isFqhcPpsService() { return "5".equals(pymtMethodFlag); }
        public boolean isNonCovered() { return "5".equals(litemActFlag); }

        public boolean isOtherLine() { return "00".equals(compAdjFlag); }
        public boolean isMedicalLine() { return "01".equals(compAdjFlag); }
        public boolean isMentalLine() { return "02".equals(compAdjFlag); }
        public boolean isMod59Line() { return "03".equals(compAdjFlag); }
    }

    public record ClaimInput(
            String providerNumber,
            String carrier,
            String locality,
            BigDecimal maPlanAmt,
            String srvcFromDate,
            String srvcThruDate,
            List<ServiceLineInput> lines
    ) {
        public String carrierLocality() {
            return carrier + locality;
        }
    }

    public record LineOutput(
            BigDecimal pymt,
            BigDecimal addOnPymt,
            BigDecimal coin,
            int returnCode
    ) {
        public static LineOutput zero(int returnCode) {
            return new LineOutput(BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO, returnCode);
        }
    }

    public record ClaimOutput(
            String calcVers,
            BigDecimal totClmPymt,
            BigDecimal totClmCoin,
            BigDecimal geoAdjFact,
            int clmReturnCode,
            List<LineOutput> lines
    ) {}
}
