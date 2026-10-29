/*
 * FIXTURE DATA — every value below is the fictional demo content shown in the Figma design.
 * Browser-only sample records; real grant discovery and synchronization are not configured.
 * Source of truth for the numbers: Figma frame 13:3 (snapshot 16 Oct 2026).
 */
window.FIXTURE = {
  opportunities: [
    { rank: "01", score: 96, grant: "Small Steps Fund", funder: "Juniper Hope Foundation", focus: "Children · Medical", pillar: "Brave Friends", region: "Cincinnati/Northern Kentucky", size: "$25–50k", deadline: "18 Dec 2026", remaining: "2 months", funding: "Private", assets: "$24M", assetsNote: "Preference met", status: "Review", topicTags: ["children", "medical"], program: "Brave Friends", awardMin: 25000, awardMax: 50000, assetsMillions: 24, opensOn: "2026-10-01", deadlineISO: "2026-12-18", budget: 250000, adultsOnly: false, petAdoption: false, outsideNetwork: false },
    { rank: "02", score: 92, grant: "Comfort & Connection", funder: "Meadowlight Foundation", focus: "Pet therapy · ICU", pillar: "Brave Pets", region: "Hartford, CT", size: "$20–40k", deadline: "12 Jan 2027", remaining: "3 months", funding: "Private", assets: "$18M", assetsNote: "Preference met", status: "Review", topicTags: ["children", "pets", "pet therapy", "ICU", "children's hospital networks"], program: "Brave Pets", awardMin: 20000, awardMax: 40000, assetsMillions: 18, opensOn: "2026-10-12", deadlineISO: "2027-01-12", budget: 500000, adultsOnly: false, petAdoption: false, outsideNetwork: false },
    { rank: "03", score: 88, grant: "Pages of Possibility", funder: "Alder Grove Trust", focus: "Books · Literacy", pillar: "Brayden’s Books", region: "National, city non-restrictive", size: "$10–25k", deadline: "29 Jan 2027", remaining: "3.5 months", funding: "Private", assets: "$12M", assetsNote: "Preference met", status: "Review", topicTags: ["children", "book programs/literacy"], program: "Brayden's Books", awardMin: 10000, awardMax: 25000, assetsMillions: 12, opensOn: "2026-11-01", deadlineISO: "2027-01-29", budget: 300000, adultsOnly: false, petAdoption: false, outsideNetwork: false },
    { rank: "04", score: 81, grant: "Child Wellness Access", funder: "Demo Community Health Office", focus: "Health/Human Services", pillar: "Brave Friends", region: "Dayton, OH", size: "$15–30k", deadline: "05 Feb 2027", remaining: "3.7 months", funding: "Public / gov.", assets: "N/A", assetsNote: "Public funder", status: "Review", topicTags: ["children", "medical", "health/human services", "children's hospital networks"], program: "Brave Friends", awardMin: 15000, awardMax: 30000, assetsMillions: null, opensOn: "2026-11-05", deadlineISO: "2027-02-05", budget: 800000, adultsOnly: false, petAdoption: false, outsideNetwork: false },
    { rank: "05", score: 68, grant: "Family Care Connections", funder: "Willow Bridge Fund", focus: "Children’s medical daycare", pillar: "Brave Friends", region: "New Orleans", size: "$10–20k", deadline: "15 Jan 2027", remaining: "3 months", funding: "Private", assets: "Unknown", assetsNote: "Verify assets", status: "Review", topicTags: ["children", "medical", "health/human services", "children's medical daycare"], program: "Brave Friends", awardMin: 10000, awardMax: 20000, assetsMillions: null, opensOn: "2026-10-15", deadlineISO: "2027-01-15", budget: 400000, adultsOnly: false, petAdoption: false, outsideNetwork: false }
  ],
  scoreBands: [
    { range: "90–100", applied: 6, useful: 2, below: 0, total: 8 },
    { range: "80–89", applied: 9, useful: 3, below: 0, total: 12 },
    { range: "70–79", applied: 9, useful: 3, below: 0, total: 12 },
    { range: "Below 70", applied: 0, useful: 0, below: 48, total: 48 }
  ],
  submissions: [
    { end: "07 Aug", n: 2 }, { end: "21 Aug", n: 3 }, { end: "04 Sep", n: 4 },
    { end: "18 Sep", n: 5 }, { end: "02 Oct", n: 4 }, { end: "16 Oct", n: 6, current: true }
  ],
  regions: [
    { name: "Northeast", available: 28, applied: 8, pct: "29%" },
    { name: "Southeast", available: 20, applied: 7, pct: "35%" },
    { name: "Midwest", available: 14, applied: 4, pct: "29%" },
    { name: "West", available: 10, applied: 3, pct: "30%" },
    { name: "Nationwide", available: 8, applied: 2, pct: "25%" }
  ],
  // Amounts in USD thousands; null = no awards. Order: NE, SE, MW, W, Nationwide.
  pillars: [
    { name: "Brave Friends", applied: 11, awards: 4, amounts: [40, 50, 30, null, null], total: 120 },
    { name: "Brave Pets", applied: 8, awards: 2, amounts: [30, null, null, 30, 20], total: 80 },
    { name: "Brayden's Books", applied: 5, awards: 2, amounts: [null, 20, 10, null, 10], total: 40 }
  ],
  // `bar` = bar width as a percentage of the 265px track in the design.
  sources: [
    { name: "Partner referrals", sessions: 720, share: "30%", bar: 42.45, donors: 48, vols: 24 },
    { name: "Organic search", sessions: 960, share: "40%", bar: 56.6, donors: 36, vols: 12 },
    { name: "Social", sessions: 480, share: "20%", bar: 28.3, donors: 24, vols: 18 },
    { name: "Direct / email", sessions: 240, share: "10%", bar: 14.15, donors: 12, vols: 6 }
  ],
  geography: [
    { name: "Northeast", sessions: 800, share: "33%", bar: 47.17, donors: 48, vols: 18 },
    { name: "Southeast", sessions: 720, share: "30%", bar: 42.45, donors: 36, vols: 24 },
    { name: "Midwest", sessions: 480, share: "20%", bar: 28.3, donors: 24, vols: 12 },
    { name: "West", sessions: 400, share: "17%", bar: 23.58, donors: 12, vols: 6 }
  ]
};
