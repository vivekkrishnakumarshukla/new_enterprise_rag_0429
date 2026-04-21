const { expect } = require('@playwright/test');
class HomePage {
  constructor(page) {
    this.page = page;
  }

  
  async verifyPageTitle(expectedText) {
    await expect(this.page).toHaveTitle(new RegExp("Products", 'i'));
  }
}

module.exports = { HomePage };
