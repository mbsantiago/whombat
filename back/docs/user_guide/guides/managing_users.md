# Managing User Accounts

User account management helps administrators control who can access a Whombat instance while preserving the work associated with each account.
From the Admin page, you can create accounts, find users, change access, and replace passwords.
Only administrators can open this page.

## Open the Admin page

Sign in as an administrator and choose **Admin** in the navigation.
On a new Whombat instance, the first account created is an administrator.

## Create an account

1. Choose **Create account**.
2. Enter a username, name, email address, and password.
3. Enter the password again to confirm it, then choose **Create account**.

Passwords must contain at least eight characters, including a letter and a number.
New accounts start as active, non-administrator accounts.
Share the initial password with the user privately.

## Find accounts and show inactive users

Use the search field to find accounts by part of a username, name, or email address.
Search does not distinguish uppercase from lowercase.

Inactive accounts are hidden by default.
Turn on **Show inactive users** to include them in the list.
Turn it off again to return to active accounts only.

## Change access

Use the **Status** control beside an account to deactivate or reactivate it.
Deactivation prevents the user from signing in, but does not delete their account or work.
To restore access, show inactive users and choose **Reactivate account**.
Administrator accounts cannot be deactivated from this page.

Use the **Role** control to promote an active regular account to administrator.
Administrators cannot change another administrator's role.
You may remove your own administrator access if another active administrator remains.
Whombat prevents changes that would leave the instance without an active administrator.

## Replace a password

Choose **Set password** beside an account, enter the new password twice, and confirm.
The same password rules apply: at least eight characters with a letter and a number.
Whombat does not send the new password to the user, so share it privately.

## Account history

Accounts cannot be permanently deleted through the Admin page.
Deactivate accounts that should no longer have access; their annotation and project history remains associated with them.
