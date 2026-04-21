const { expect } = require('@playwright/test');
const { loginPageLocators } = require('../pages/loginPage.locators');
const { homePageLocators } = require('../pages/homePage.locators');

class LoginPage {
  constructor(page) {
    this.page = page;
  }

  async enterUsername(value) {
    await this.page.locator("[data-testid='username']").fill(value);
  }

  async enterPassword(value) {
    await this.page.locator("[data-testid='password']").fill(value);
  }

  
  async open(url) {
    await this.page.goto(url);
    await this.page.waitForLoadState('domcontentloaded');
  }

  async clickLoginButton() {
    await this.page.locator('#login-button').click();
  }

  async verifyProductsTitle(expectedText = 'Products') {
    await this.page.goto(url);
    await this.page.locator("[data-testid='password']").fill('secret_sauce');
    await this.page.locator("[data-testid='login-button']").click();
    await expect(this.page.locator("[data-testid='login-button']")).toBeVisible();
  }

  async clickNewButton() {
    await this.page.goto(url);
    await this.page.locator("[data-testid='username']").fill('standard_user');
    await this.page.locator("[data-testid='password']").fill('secret_sauce');
    await this.page.locator("[data-testid='login-button']").click();
  }
}

module.exports = { LoginPage };
