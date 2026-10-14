import { DatasetOption } from "./types";

const monthlyRevenue = [
  { Month: "Jan", Revenue: 186000 },
  { Month: "Feb", Revenue: 201500 },
  { Month: "Mar", Revenue: 214300 },
  { Month: "Apr", Revenue: 228200 },
  { Month: "May", Revenue: 244900 },
  { Month: "Jun", Revenue: 251400 },
  { Month: "Jul", Revenue: 266100 },
  { Month: "Aug", Revenue: 259800 },
  { Month: "Sep", Revenue: 273500 },
  { Month: "Oct", Revenue: 288200 },
  { Month: "Nov", Revenue: 301900 },
  { Month: "Dec", Revenue: 319600 },
];

const officeCoordinates = [
  {
    Office: "New York",
    Longitude: -74.006,
    Latitude: 40.7128,
    Revenue: 150126,
  },
  {
    Office: "Chicago",
    Longitude: -87.6298,
    Latitude: 41.8781,
    Revenue: 154400,
  },
  {
    Office: "Los Angeles",
    Longitude: -118.2437,
    Latitude: 34.0522,
    Revenue: 307992,
  },
  { Office: "London", Longitude: -0.1276, Latitude: 51.5072, Revenue: 213400 },
  { Office: "Tokyo", Longitude: 139.6503, Latitude: 35.6762, Revenue: 241300 },
  {
    Office: "Sydney",
    Longitude: 151.2093,
    Latitude: -33.8688,
    Revenue: 162800,
  },
];

const regionalRevenue = [
  { City: "New York", Region: "East", Total_Revenue: 150126.1 },
  { City: "Chicago", Region: "Midwest", Total_Revenue: 154400.16 },
  { City: "Los Angeles", Region: "West", Total_Revenue: 307992.13 },
  { City: "Seattle", Region: "Northwest", Total_Revenue: 154881.8 },
  { City: "San Diego", Region: "West", Total_Revenue: 159964.28 },
  { City: "Toronto", Region: "East", Total_Revenue: 172220.44 },
  { City: "London", Region: "Europe", Total_Revenue: 205112.09 },
  { City: "Tokyo", Region: "APAC", Total_Revenue: 256117.72 },
  { City: "Sydney", Region: "ANZ", Total_Revenue: 166911.48 },
];

const countryRevenue = [
  { Country: "USA", Revenue: 772364 },
  { Country: "CAN", Revenue: 172220 },
  { Country: "GBR", Revenue: 205112 },
  { Country: "JPN", Revenue: 256117 },
  { Country: "AUS", Revenue: 166911 },
  { Country: "DEU", Revenue: 143511 },
  { Country: "FRA", Revenue: 138840 },
  { Country: "BRA", Revenue: 101944 },
  { Country: "IND", Revenue: 148300 },
];

export const DATASETS: DatasetOption[] = [
  {
    id: "monthly-revenue",
    label: "Monthly Revenue Trend",
    description: "Simple numeric time-series for bar/line/area.",
    rows: monthlyRevenue,
    defaultX: "Month",
    defaultY: "Revenue",
    styleSuggestions: ["BAR", "LINE", "AREA"],
  },
  {
    id: "office-coordinates",
    label: "Global Office Coordinates",
    description: "Longitude/Latitude set for visx geo point map.",
    rows: officeCoordinates,
    defaultX: "Longitude",
    defaultY: "Latitude",
    styleSuggestions: ["GEO_POINT"],
  },
  {
    id: "regional-revenue",
    label: "City + Region Revenue (Needs Mapping)",
    description:
      "Uses non-country labels (city/region) and demonstrates geo mapping into ISO-A3 for choropleth.",
    rows: regionalRevenue,
    defaultX: "City",
    defaultY: "Total_Revenue",
    styleSuggestions: ["CHOROPLETH", "BAR"],
  },
  {
    id: "country-revenue",
    label: "Country Revenue (ISO-A3)",
    description: "Directly choropleth-ready dataset.",
    rows: countryRevenue,
    defaultX: "Country",
    defaultY: "Revenue",
    styleSuggestions: ["CHOROPLETH", "BAR"],
  },
];
