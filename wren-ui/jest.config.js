/** @type {import('ts-jest').JestConfigWithTsJest} */
module.exports = {
  preset: 'ts-jest',
  testEnvironment: 'node',
  moduleNameMapper: {
    '^@server/(.*)$': '<rootDir>/src/apollo/server/$1',
    // Mirror tsconfig "paths" so modules importing via the @/ alias (e.g.
    // sseUtils) resolve under jest as well.
    '^@/(.*)$': '<rootDir>/src/$1',
  },
  modulePathIgnorePatterns: ['<rootDir>/e2e/'],
};
